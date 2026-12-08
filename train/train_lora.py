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
import argparse, json, os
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
def load(pth):
    rows, drop = [], 0
    for l in open(pth):
        r = json.loads(l)
        if len(r["input_ids"]) <= a.max_len: rows.append(r)
        else: drop += 1
    print(pth, len(rows), "kept,", drop, "dropped(maxlen)", flush=True)
    return rows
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
tok = AutoTokenizer.from_pretrained(a.tok)
model = AutoModelForCausalLM.from_pretrained(a.base, dtype=torch.bfloat16,
    attn_implementation="sdpa")
model.config.use_cache = False
lora = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.05,
    target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"],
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
tr = Trainer(model=model, args=args, train_dataset=DS(load(a.data + "/train.jsonl")),
    eval_dataset=DS(load(a.data + "/dev.jsonl")), data_collator=collate)
tr.train()
model.save_pretrained(a.out + "/final_adapter")
tok.save_pretrained(a.out + "/final_adapter")
open(a.out + "/DONE", "w").write("done")
print("DONE-SAVE", a.out + "/final_adapter", flush=True)
