#!/usr/bin/env python3
"""Build a pinned dataset with diagnostic-feedback recovery turns."""
from collections import Counter
from audit_mix import catalog, quarantined_dev
from focused_mix import select
import argparse
import json
from pathlib import Path
import sys

from assemble_gen4 import DEV_ID, GROUPS, write
from export_sft import ROOT, declared_namespaces, holdout_issues
from sft_converter import load_jsonl

sys.path.insert(0, str(ROOT / "eval"))
from feedback import recovery_feedback
from grounded import observations, prompt_with_evidence


HARD_SKILLS = ("query", "event", "entity", "service", "port", "rest", "authorization")
GEN6_IMPLEMENTATIONS = {
    f"exercise-gen6-{family}-{shape}-{variant}"
    for family in HARD_SKILLS for shape in range(3) for variant in range(2)
}


def recovery_samples():
    folder = ROOT / "data/train"
    implementations = {r["id"]: r for r in load_jsonl(folder / "exercises-gen4-composition-bare.jsonl")}
    for name in ("repair", "semantic-repair", "observed-repair"):
        prefix = "gen5" if name == "observed-repair" else "gen4"
        for record in load_jsonl(folder / f"exercises-{prefix}-{name}-bare.jsonl"):
            parent = record["id"].removesuffix("-" + name)
            source = implementations[parent]
            evidence = record["real_verification"]
            semantic = evidence["start_check"]["valid"]
            yield {
                "id": record["id"] + "-feedback",
                "group": "diagnostic-recovery",
                "parent": parent,
                "messages": [
                    {"role": "system", "content": source["context"]["system"]},
                    {"role": "user", "content": source["context"]["user"]},
                    {"role": "assistant", "content": json.dumps({"files": record["expected"]["start_files"]})},
                    {"role": "user", "content": recovery_feedback(
                        {"reason": "daemon test failed" if semantic else "daemon check failed"},
                        json.dumps(evidence["start_check"]), json.dumps(evidence.get("start_test", {})),
                    )},
                    {"role": "assistant", "content": record["response"]["content"]},
                ],
                "tools": [], "loss_mask": [False, False, False, False, True],
            }


def benchmark_recovery_samples():
    folder = ROOT / "data/train"
    paths = [*folder.glob("exercises-gen6-*-bare.jsonl"), folder / "exercises-gen4-composition-bare.jsonl",
             folder / "exercises-langcover-native-expressions.jsonl",
             *sorted(folder.glob("exercises-v4-first-draft-*-bare.jsonl")),
             *sorted(folder.glob("exercises-v5-first-draft-*-bare.jsonl")),
             *sorted(folder.glob("exercises-v6-first-draft-*-bare.jsonl"))]
    sources = {r["id"]: r for path in paths for r in load_jsonl(path)}
    repair_files = [folder / f"exercises-benchmark-{name}-bare.jsonl" for name in ("repair", "extra-repair", "cold-repair")]
    repair_files.extend(sorted(folder.glob("exercises-benchmark-v4-repair-*-bare.jsonl")))
    repair_files.extend(sorted(folder.glob("exercises-benchmark-v5-repair-*-bare.jsonl")))
    repair_files.extend(sorted(folder.glob("exercises-benchmark-v6-repair-*-bare.jsonl")))
    repairs = [row for path in repair_files for row in load_jsonl(path)]
    for row in repairs:
        source = sources[row["implementation_id"]]
        evidence = row["real_verification"]
        yield {
            "id": row["id"] + "-feedback",
            "group": "diagnostic-recovery",
            "parent": source["id"],
            "messages": [
                {"role": "system", "content": source["context"]["system"]},
                {"role": "user", "content": source["context"]["user"]},
                {"role": "assistant", "content": json.dumps({"files": row["expected"]["start_files"]})},
                {"role": "user", "content": recovery_feedback(
                    {"reason": "daemon test failed" if evidence["start_check"]["valid"] else "daemon check failed"},
                    json.dumps(evidence["start_check"]), json.dumps(evidence.get("start_test", {})),
                )},
                {"role": "assistant", "content": row["response"]["content"]},
            ],
            "tools": [], "loss_mask": [False, False, False, False, True],
        }



def grounded_samples():
    folder = ROOT / "data/train"
    paths = [folder / f"exercises-benchmark-{name}-bare.jsonl" for name in ("verdict", "cold-verdict")]
    paths.extend(sorted(folder.glob("exercises-benchmark-v5-verdict-*-bare.jsonl")))
    paths.append(folder / "exercises-benchmark-v6-verdict-native-bare.jsonl")
    rows = [row for path in paths for row in load_jsonl(path)]
    for row in rows:
        evidence = row["real_verification"]
        valid = evidence["check"]["valid"]
        observed = observations(0 if valid else 1, json.dumps(evidence["check"]),
                                0 if valid else None, json.dumps(evidence.get("test")))
        answer = json.loads(row["response"]["content"])
        if not valid:
            first = observed["diagnostics"][0]
            answer["evidence"] = {key: first[key] for key in ("path", "line", "code")}
        yield {
            "id": row["id"] + "-grounded", "group": "grounded-verification",
            "messages": [
                {"role": "system", "content": row["context"]["system"]},
                {"role": "user", "content": prompt_with_evidence(row["context"]["user"], observed)},
                {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
            ],
            "tools": [], "loss_mask": [False, False, True],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chat", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mix-profile", choices=("qualified", "focused"), default="qualified")
    args = parser.parse_args()
    samples = [s for group in GROUPS for s in load_jsonl(args.chat / f"{group}.jsonl")]
    implementation_ids = {row["id"] for row in samples if row["group"] == "one-shot-eval-protocol-bare"}
    new_pack = {
        row["id"]
        for family in ("event", "service", "rest", "authorization", "entity")
        for row in load_jsonl(ROOT / "data/train" / f"exercises-impl-{family}-bare.jsonl")
    }
    folder = ROOT / "data/train"
    v4 = {row["id"]
          for stem in ("exercises-v4-first-draft", "exercises-benchmark-v4-completion", "exercises-benchmark-v4-repair")
          for family in ("entity", "service", "rest", "authorization", "invariant")
          for row in load_jsonl(folder / f"{stem}-{family}-bare.jsonl")}
    v5 = {row["id"]
          for stem in ("exercises-v5-first-draft", "exercises-benchmark-v5-repair")
          for family in ("entity", "event", "rest", "authorization")
          for row in load_jsonl(folder / f"{stem}-{family}-bare.jsonl")}
    v5.update(row["id"] for row in load_jsonl(folder / "exercises-benchmark-v5-repair-scenario-bare.jsonl"))
    v6 = {row["id"]
          for stem in ("exercises-v6-first-draft", "exercises-benchmark-v6-repair")
          for family in ("port", "native", "service")
          for row in load_jsonl(folder / f"{stem}-{family}-bare.jsonl")}
    missing = (GEN6_IMPLEMENTATIONS | new_pack | v4 | v5 | v6) - implementation_ids
    if missing:
        parser.error("Implementation coverage missing from export: " + ", ".join(sorted(missing)))
    samples.extend(recovery_samples())
    benchmark_rows = list(benchmark_recovery_samples())
    if not {row["id"].removesuffix("-feedback") for row in benchmark_rows} <= implementation_ids:
        parser.error("benchmark repair missing from verified export")
    samples.extend(benchmark_rows)
    grounded = list(grounded_samples())
    verdict_ids = {row["id"] for row in samples if row["group"] == "one-shot-verdict-protocol-bare"}
    if not {row["id"].removesuffix("-grounded") for row in grounded} <= verdict_ids:
        parser.error("grounded verification source missing from verified export")
    samples.extend(grounded)
    splits = {"train": [], "dev": []}
    seen = set()
    for sample in samples:
        sid = sample["id"]
        if sid in seen or holdout_issues(sample["messages"]):
            parser.error(f"duplicate or acceptance overlap: {sid}")
        seen.add(sid)
        parent = sample.get("parent", sid.removesuffix("-observed-repair"))
        split = "dev" if DEV_ID.fullmatch(parent) else "train"
        splits[split].append(sample)
    excluded = set(quarantined_dev(splits, catalog(ROOT / "data/train")))
    splits["dev"] = [s for s in splits["dev"] if s["id"] not in excluded]
    removed = []
    if args.mix_profile == "focused":
        splits["train"], removed = select(splits["train"])
        if not removed:
            parser.error("focused profile found no verified duplicate repair targets")
    namespaces = [declared_namespaces([s["messages"] for s in split]) for split in splits.values()]
    if not all(splits.values()) or namespaces[0] & namespaces[1]:
        parser.error("empty split or train/dev namespace overlap")
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for split, rows in splits.items():
        manifest[split] = {
            "sha256": write(args.out / f"{split}-chat.jsonl", rows),
            "samples": len(rows),
            "groups": dict(Counter(r["group"] for r in rows)),
            "ids": [r["id"] for r in rows],
        }
    (args.out / "mix.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.out / "split-qualification.json").write_text(json.dumps({
        "quarantined_dev_ids": sorted(excluded),
        "mix_profile": args.mix_profile,
        "deduplicated_targets": removed,
        "reason": "train lineage or namespace-normalized exact solution shape overlaps dev",
    }, indent=2) + "\n")
    print({name: row["samples"] for name, row in manifest.items()})


if __name__ == "__main__":
    main()
