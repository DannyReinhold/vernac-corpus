"""Audit effective supervised tokens and lineage across prepared splits."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

TRAIN = Path(__file__).resolve().parents[1] / "data/train"


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def catalog(folder):
    result = {}
    for path in sorted(folder.glob("*.jsonl")):
        for record in jsonl(path):
            identity = record.get("id", record.get("run_id"))
            if identity:
                result[identity] = record
    return result


def source_for(sample, records):
    identity = sample["id"]
    for candidate in (identity, identity.removesuffix("-feedback"), identity.removesuffix("-grounded")):
        if candidate in records:
            return records[candidate]
    return {}


def target_shape(row):
    """Fingerprint exact solution structure with namespace spellings normalized."""
    answer = row.get("response", {}).get("content")
    if not isinstance(answer, str):
        return None
    try:
        files = json.loads(answer).get("files")
    except (ValueError, AttributeError):
        return None
    if not isinstance(files, dict) or not files:
        return None
    bodies = list(files.values())
    if not all(isinstance(body, str) for body in bodies):
        return None
    namespaces = set(re.findall(r"(?m)^\s*namespace\s+([\w.]+)\s*;", "\n".join(bodies)))
    normalized = []
    for source in bodies:
        for ns in sorted(namespaces, key=lambda value: (-len(value), value)):
            source = re.sub(r"(?<![\w.])" + re.escape(ns) + r"(?!\w)", "@namespace", source)
        normalized.append(source.strip())
    return hashlib.sha256("\0".join(sorted(normalized)).encode()).hexdigest()


def lineage(sample, records):
    row = source_for(sample, records)
    root = (row.get("implementation_id") or row.get("lineage_id")
            or sample.get("parent") or row.get("id") or sample["id"])
    return root, target_shape(records.get(root, row))


def quarantined_dev(splits, records):
    """Exclude entire dev families of adjacent records sharing a known source."""
    train = {key for sample in splits["train"] for key in lineage(sample, records) if key}
    related = set()
    for sample in splits["dev"]:
        root, shape = lineage(sample, records)
        if root in train or (shape and shape in train):
            related.add(root)
    return [sample["id"] for sample in splits["dev"] if lineage(sample, records)[0] in related]


def summarize(folder, records):
    splits, origins, shapes = {}, defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    for split in ("train", "dev"):
        chat = jsonl(folder / "input" / f"{split}-chat.jsonl")
        tokens = jsonl(folder / "dataset" / f"{split}.jsonl")
        if [row["id"] for row in chat] != [row["id"] for row in tokens]:
            raise ValueError(f"{split} chat and tokenized IDs differ")
        counts = defaultdict(Counter)
        unknown = []
        for sample, encoded in zip(chat, tokens):
            row = source_for(sample, records)
            family = row.get("family") or row.get("focus") or "unclassified"
            if family == "unclassified":
                unknown.append(sample["id"])
            lost = sum(label != -100 for label in encoded["labels"])
            root, shape = lineage(sample, records)
            origins[root][split].append(sample["id"])
            if shape:
                shapes[shape][split].append(sample["id"])
            for axis, key in (("families", family), ("formats", sample["group"]), ("family_format", family + "/" + sample["group"])):
                count = counts[axis].setdefault(key, Counter())
                count["records"] += 1
                count["loss_tokens"] += lost
        total_tokens = sum(row["loss_tokens"] for row in counts["families"].values())
        if not total_tokens:
            raise ValueError(f"{split} has no supervised tokens")
        for axis in counts.values():
            for value in axis.values():
                value["token_share"] = value["loss_tokens"] / total_tokens
        splits[split] = {"records": len(chat), "loss_tokens": total_tokens, **dict(counts), "unclassified": unknown}
    return {"tokenizer_sha256": json.loads((folder / "dataset/tokenization.json").read_text())["tokenizer_sha256"],
            "splits": splits, "lineage_overlap": {k: v for k, v in origins.items() if len(v) > 1},
            "exact_shape_overlap": {k: v for k, v in shapes.items() if len(v) > 1},
            "unique_lineages": {s: sum(s in origins[k] for k in origins) for s in ("train", "dev")}}


def compare_budget(candidate, baseline, tolerance):
    if candidate["tokenizer_sha256"] != baseline["tokenizer_sha256"]:
        raise ValueError("retention budget requires matching tokenizers")
    current = candidate["splits"]["train"]["families"]
    previous = baseline["splits"]["train"]["families"]
    return {family: {"previous": row["token_share"], "current": current.get(family, {}).get("token_share", 0)}
            for family, row in previous.items()
            if family != "unclassified" and row["token_share"] >= .01
            and current.get(family, {}).get("token_share", 0) < row["token_share"] * (1 - tolerance)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prep", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--max-relative-share-drop", type=float, default=.15)
    parser.add_argument("--strict", action="store_true", help="Fail on known lineage or exact shape overlap")
    args = parser.parse_args()
    if not 0 <= args.max_relative_share_drop <= 1:
        parser.error("share drop must be between zero and one")
    audit = summarize(args.prep, catalog(TRAIN))
    baseline = args.baseline
    if baseline is None:
        directory = TRAIN.parent / "evidence/methodology"
        for path in sorted(directory.glob("*-token-budget.json")):
            if json.loads(path.read_text())["tokenizer_sha256"] == audit["tokenizer_sha256"]:
                baseline = path
                break
    if baseline:
        audit["retention_baseline"] = baseline.name
        audit["retention_budget_violations"] = compare_budget(
            audit, json.loads(baseline.read_text()), args.max_relative_share_drop)
    path = args.prep / "mix-audit.json"
    path.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
    print(f"Mix audit: {path} (lineage overlaps {len(audit['lineage_overlap'])}, "
          f"exact shape overlaps {len(audit['exact_shape_overlap'])})")
    if args.strict and (audit["lineage_overlap"] or audit["exact_shape_overlap"]):
        parser.exit(2, "Train/dev lineage or exact target overlap. Inspect mix-audit.json.\n")
    if audit.get("retention_budget_violations"):
        parser.exit(2, "Protected family token share fell below budget. Inspect mix-audit.json.\n")


if __name__ == "__main__":
    main()
