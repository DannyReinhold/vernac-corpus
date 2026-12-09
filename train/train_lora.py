#!/usr/bin/env python3
"""LoRA SFT training for a causal LM on pretokenized jsonl (input_ids/labels).

All paths are arguments so the same script serves every model / GPU:
  python3 train_lora.py \
    --base /root/qwen3-4b --tok /root/qwen3-4b \
    --data /workspace/vc-sft/dataset-4b \
    --out /workspace/vc-sft/run-4b --max-len 8192

Defaults of the hyperparameters mirror the vernac-corpus SFT runs
(LoRA r=16 alpha=32 lr 1e-4, 2 epochs, bf16, loss on assistant+tool_calls only
via the pretokenized labels).
"""
import argparse, hashlib, json
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from pretokenize import tokenizer_fingerprint
import torch
from torch.utils.data import Dataset
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, TrainingArguments
from peft import LoraConfig, get_peft_model
p = argparse.ArgumentParser()
p.add_argument("--base", default="/workspace/vc-sft/models/qwen4-35b-a3b")
p.add_argument("--tok", default="/workspace/vc-sft/models/qwen4-35b-a3b/tokenizer-compat")
p.add_argument("--data", default="/workspace/vc-sft/dataset")
p.add_argument("--out", default="/workspace/vc-sft/run")
p.add_argument("--max-len", type=int, required=True)
p.add_argument("--epochs", type=float, default=2.0)
p.add_argument("--lr", type=float, default=1e-4)
p.add_argument("--lora-r", type=int, default=16)
p.add_argument("--lora-alpha", type=int, default=32)
p.add_argument("--micro-bs", type=int, default=1)
p.add_argument("--grad-accum", type=int, default=4)
a = p.parse_args()
data_dir = Path(a.data)
output = Path(a.out)
if output.exists() and any(output.iterdir()):
    p.error("--out must be a fresh run directory")
stats = json.loads((data_dir / "tokenization.json").read_text())
mix = json.loads((data_dir / "mix.json").read_text())

def load(split):
    payload = (data_dir / f"{split}.jsonl").read_bytes()
    if hashlib.sha256(payload).hexdigest() != stats[split]["sha256"]:
        raise ValueError(f"{split}: tokenized data hash mismatch")
    rows = [json.loads(line) for line in payload.splitlines()]
    if not rows or [row["id"] for row in rows] != mix[split]["ids"]:
        raise ValueError(f"{split}: tokenized split differs from the training mix")
    for row in rows:
        ids, labels = row["input_ids"], row["labels"]
        if (not 0 < len(ids) <= a.max_len or len(ids) != len(labels)
                or not any(label != -100 for label in labels)
                or any(label not in (-100, token) for token, label in zip(ids, labels))):
            raise ValueError(f"{row['id']}: invalid pretokenized row")
    return rows

train_rows, dev_rows = load("train"), load("dev")
if {row["id"] for row in train_rows} & {row["id"] for row in dev_rows}:
    raise ValueError("train/dev ID overlap")
tok = AutoTokenizer.from_pretrained(a.tok, local_files_only=True)
if tokenizer_fingerprint(tok) != stats["tokenizer_sha256"]:
    raise ValueError("training tokenizer differs from the pretokenizer")
output.mkdir(parents=True, exist_ok=True)
for name in ("mix.json", "tokenization.json"):
    shutil.copyfile(data_dir / name, output / name)

qualification = {}
for name in ("mix-audit.json", "split-qualification.json"):
    artifact = data_dir / name
    if artifact.is_file():
        payload = artifact.read_bytes()
        (output / name).write_bytes(payload)
        qualification[name] = hashlib.sha256(payload).hexdigest()

target_modules = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
recipe = {
    "method": "lora-sft", "epochs": a.epochs, "lr": a.lr,
    "lora_r": a.lora_r, "lora_alpha": a.lora_alpha, "lora_dropout": 0.05,
    "target_modules": target_modules, "micro_batch": a.micro_bs, "grad_accum": a.grad_accum,
    "max_len": a.max_len, "precision": "bf16", "attention": "sdpa", "seed": 42,
    "scheduler": "cosine", "warmup_steps": 8, "gradient_checkpointing": "non-reentrant",
    "checkpoint_selection": "lowest epoch dev loss", "world_size": int(os.environ.get("WORLD_SIZE", "1")),
}
provenance = {
    "schema": 1,
    "comparison": {
        "chat_splits": {split: mix[split]["sha256"] for split in ("train", "dev")},
        "recipe": recipe,
        "trainer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "renderer_sha256": hashlib.sha256(
            (Path(__file__).resolve().parents[1] / "training/pretokenize.py").read_bytes()
        ).hexdigest(),
    },
    "base_config_sha256": hashlib.sha256((Path(a.base) / "config.json").read_bytes()).hexdigest(),
    "tokenization": stats,
    "qualification_artifacts": qualification,
    "packages": {package: version(package) for package in ("torch", "transformers", "peft", "accelerate")},
}

class DS(Dataset):
    def __init__(self, rows): self.rows = rows
    def __len__(self): return len(self.rows)
    def __getitem__(self, i):
        r = self.rows[i]
        return {"input_ids": r["input_ids"], "labels": r["labels"]}
def collate(batch, pad=0):
    ml = max(len(b["input_ids"]) for b in batch)
    ids, lab, att = [], [], []
    for b in batch:
        k = ml - len(b["input_ids"])
        ids.append(b["input_ids"] + [pad]*k)
        lab.append(b["labels"] + [-100]*k)
        att.append([1]*len(b["input_ids"]) + [0]*k)
    return {"input_ids": torch.tensor(ids), "labels": torch.tensor(lab),
            "attention_mask": torch.tensor(att)}
model = AutoModelForCausalLM.from_pretrained(a.base, dtype=torch.bfloat16,
    attn_implementation="sdpa")
model.config.use_cache = False
lora = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.05,
    target_modules=target_modules,
    task_type="CAUSAL_LM")
model = get_peft_model(model, lora)
model.print_trainable_parameters()
args = TrainingArguments(output_dir=a.out, num_train_epochs=a.epochs,
    per_device_train_batch_size=a.micro_bs, per_device_eval_batch_size=a.micro_bs,
    gradient_accumulation_steps=a.grad_accum, learning_rate=a.lr,
    lr_scheduler_type="cosine", warmup_steps=8, logging_steps=5,
    eval_strategy="epoch", save_strategy="epoch", save_total_limit=4,
    bf16=True, gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},
    report_to=[], load_best_model_at_end=True, metric_for_best_model="eval_loss",
    greater_is_better=False, dataloader_num_workers=2, seed=42)
tr = Trainer(model=model, args=args, train_dataset=DS(train_rows),
    eval_dataset=DS(dev_rows), data_collator=collate)
manifest = output / "training-provenance.json"
manifest.write_text(json.dumps(provenance, indent=2) + "\n")
tr.train()
model.save_pretrained(a.out + "/final_adapter")
tok.save_pretrained(a.out + "/final_adapter")
provenance["result"] = {
    "optimizer_steps": tr.state.global_step,
    "best_checkpoint": Path(tr.state.best_model_checkpoint).name if tr.state.best_model_checkpoint else None,
    "best_dev_loss": tr.state.best_metric,
    "adapter_sha256": hashlib.sha256((output / "final_adapter/adapter_model.safetensors").read_bytes()).hexdigest(),
}
manifest.write_text(json.dumps(provenance, indent=2) + "\n")
(output / "DONE").write_text("done\n")
print("DONE-SAVE", a.out + "/final_adapter", flush=True)
