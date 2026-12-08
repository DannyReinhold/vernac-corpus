#!/usr/bin/env python3
"""Materialize the pinned Gen 4 input mix and namespace-grouped dev split."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from export_sft import declared_namespaces, holdout_issues
from sft_converter import load_jsonl

GROUPS = (
    "one-shot-eval-protocol-bare",
    "one-shot-verdict-protocol-bare",
    "worker-multiturn",
    "worker-harness-completion",
    "workflow-implementation",
    "workflow-implementation-bare",
)
DEV_ID = re.compile(r"exercise-gen4-[a-z]+-(?:04|08)(?:-(?:repair|valid|invalid))?$")


def write(path, records):
    payload = "".join(
        json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        for record in records
    )
    path.write_text(payload)
    return hashlib.sha256(payload.encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chat", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    samples = [
        sample
        for group in GROUPS
        for sample in load_jsonl(args.chat / f"{group}.jsonl")
    ]
    if len({s["id"] for s in samples}) != len(samples):
        parser.error("duplicate sample ids")
    dev = [s for s in samples if DEV_ID.fullmatch(s["id"])]
    train = [s for s in samples if not DEV_ID.fullmatch(s["id"])]
    if not dev:
        parser.error("no Gen 4 dev samples")
    dev_namespaces = declared_namespaces([s["messages"] for s in dev])
    if not dev_namespaces or dev_namespaces & declared_namespaces(
        [s["messages"] for s in train]
    ):
        parser.error("missing dev namespaces or train/dev namespace overlap")
    if any(holdout_issues(s["messages"]) for s in samples):
        parser.error("frozen acceptance namespace in assembled mix")
    for sample in samples:
        messages, mask = sample["messages"], sample["loss_mask"]
        if (
            len(messages) != len(mask)
            or not any(mask)
            or any(
                flag and message["role"] != "assistant"
                for message, flag in zip(messages, mask)
            )
        ):
            parser.error(f'invalid loss mask: {sample["id"]}')

    args.out.mkdir(parents=True, exist_ok=True)
    metadata = {}
    for split, records in (("train", train), ("dev", dev)):
        metadata[split] = {
            "sha256": write(args.out / f"{split}-chat.jsonl", records),
            "samples": len(records),
            "groups": dict(Counter(record["group"] for record in records)),
            "ids": [record["id"] for record in records],
        }
    (args.out / "mix.json").write_text(json.dumps(metadata, indent=2) + "\n")
    for split, info in metadata.items():
        print(f'{split}: {info["samples"]} samples, sha256 {info["sha256"]}')


if __name__ == "__main__":
    main()
