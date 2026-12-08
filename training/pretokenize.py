"""Tokenize exactly the assembled splits and supervise generated assistant spans."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import tempfile

from transformers import AutoTokenizer


def tokenizer_fingerprint(tokenizer):
    payload = json.dumps({
        "backend": tokenizer.backend_tokenizer.to_str(),
        "chat_template": tokenizer.chat_template,
        "special_tokens": tokenizer.special_tokens_map,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()



def prefix_labels(tokenizer, sample, seq_limit):
    """Use exact character boundaries when a native template has no generation blocks."""
    messages = sample["messages"]
    options = dict(tools=sample.get("tools") or None, tokenize=False, enable_thinking=False)
    text = tokenizer.apply_chat_template(messages, add_generation_prompt=False, **options)
    tokenized = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
    ids = tokenized["input_ids"]
    labels = [-100] * len(ids)
    if not 0 < len(ids) <= seq_limit:
        raise ValueError(f"{sample['id']}: invalid sequence length")
    for index, flag in enumerate(sample["loss_mask"]):
        if not flag:
            continue
        prompt = tokenizer.apply_chat_template(messages[:index], add_generation_prompt=True, **options)
        completed = tokenizer.apply_chat_template(messages[:index+1], add_generation_prompt=False, **options).rstrip()
        if not (text.startswith(completed) and completed.startswith(prompt)):
            raise ValueError(f"{sample['id']}: template cannot reconstruct assistant boundaries")
        left, right = len(prompt), len(completed)
        selected = [i for i, (start, end) in enumerate(tokenized["offset_mapping"])
                    if start < right and end > left]
        if not selected or any(not left <= tokenized["offset_mapping"][i][0] <
                               tokenized["offset_mapping"][i][1] <= right for i in selected):
            raise ValueError(f"{sample['id']}: token crosses assistant boundary")
        if ids[selected[-1]] != tokenizer.eos_token_id:
            raise ValueError(f"{sample['id']}: missing assistant EOS")
        for i in selected:
            labels[i] = ids[i]
    return {"id": sample["id"], "group": sample["group"], "input_ids": ids, "labels": labels}

def render(tokenizer, sample, seq_limit):
    messages = sample["messages"]
    mask = sample["loss_mask"]
    if len(mask) != len(messages) or not any(mask) or any(
        flag and message["role"] != "assistant" for flag, message in zip(mask, messages)
    ):
        raise ValueError(f"{sample['id']}: invalid message loss mask")
    if not re.search(r"{%-?\s*generation\s*-?%}", tokenizer.get_chat_template()):
        return prefix_labels(tokenizer, sample, seq_limit)
    encoded = tokenizer.apply_chat_template(
        messages, tools=sample.get("tools") or None, tokenize=True, return_dict=True,
        return_assistant_tokens_mask=True, add_generation_prompt=False, enable_thinking=False,
    )
    ids, generation = encoded["input_ids"], encoded["assistant_masks"]
    marker = tokenizer.convert_tokens_to_ids("<|im_start|>")
    stop = tokenizer.convert_tokens_to_ids("<|im_end|>")
    boundaries = [i for i, token in enumerate(ids) if token == marker] + [len(ids)]
    if len(boundaries) == len(messages) + 2 and tokenizer.decode(ids[boundaries[0]:boundaries[1]]).startswith(
        "<|im_start|>system\nReasoning effort is set to off."
    ):
        boundaries.pop(0)
    if not 0 < len(ids) <= seq_limit or len(boundaries) != len(messages) + 1:
        raise ValueError(f"{sample['id']}: bad sequence length or unexpected role boundaries")
    labels = [-100] * len(ids)
    for index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
        span = [i for i in range(start, end) if generation[i]]
        if messages[index]["role"] == "assistant":
            if not span or ids[span[-1]] != stop:
                raise ValueError(f"{sample['id']}: assistant span including EOS is required")
            if mask[index]:
                for i in span:
                    labels[i] = ids[i]
        elif span:
            raise ValueError(f"{sample['id']}: template supervised a non-assistant turn")
    return {"id": sample["id"], "group": sample["group"], "input_ids": ids, "labels": labels}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--seq-limit", type=int, default=8192)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("output already exists; choose a fresh dataset directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True)
    mix = json.loads((args.input / "mix.json").read_text())
    with tempfile.TemporaryDirectory(dir=args.out.parent) as temp:
        staging = Path(temp) / "dataset"
        staging.mkdir()
        stats = {"tokenizer_sha256": tokenizer_fingerprint(tokenizer)}
        for split in ("train", "dev"):
            payload = (args.input / f"{split}-chat.jsonl").read_bytes()
            rows = [json.loads(line) for line in payload.splitlines()]
            if (not rows or [row["id"] for row in rows] != mix[split]["ids"]
                    or hashlib.sha256(payload).hexdigest() != mix[split]["sha256"]):
                raise ValueError(f"{split}: input does not match the assembled mix")
            records = [render(tokenizer, row, args.seq_limit) for row in rows]
            data = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in records)
            (staging / f"{split}.jsonl").write_text(data)
            stats[split] = {
                "samples": len(records),
                "longest": max(len(r["input_ids"]) for r in records),
                "supervised_tokens": sum(sum(x != -100 for x in r["labels"]) for r in records),
                "sha256": hashlib.sha256(data.encode()).hexdigest(),
            }
        shutil.copyfile(args.input / "mix.json", staging / "mix.json")
        (staging / "tokenization.json").write_text(json.dumps(stats, indent=2) + "\n")
        staging.rename(args.out)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
