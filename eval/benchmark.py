#!/usr/bin/env python3
"""Run comparable first-attempt and warm diagnostic-recovery scores."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from runner import load_api_key, load_json

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "eval"


def frozen_order(folder):
    manifest = load_json(folder / "FROZEN.json")
    ids = []
    for row in manifest["tickets"]:
        tid = row["id"]
        payload = (folder / f"{tid}.json").read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError(f"{tid}: frozen ticket hash mismatch")
        ids.append(tid)
    actual = sorted(path.stem for path in folder.glob("ev-acc-*.json"))
    if ids != actual or len(ids) != manifest["ticket_count"]:
        raise ValueError("Frozen ticket sequence does not match the ticket directory")
    return ids


def summarize(path, expected):
    rows = [r for line in path.read_text().splitlines() if "id" in (r := json.loads(line))]
    if [r["id"] for r in rows] != expected:
        raise ValueError(f"{path}: incomplete or reordered result set")
    metrics = {}
    for label, subset in {
        "all": rows,
        "complex_implementation": [r for r in rows if r["kind"] == "implementation" and 13 <= int(r["id"][-3:]) <= 40],
        **{kind: [r for r in rows if r["kind"] == kind] for kind in ("implementation", "repair", "verification")},
        **{f"implementation/{skill}": [r for r in rows if r["kind"] == "implementation" and r["skill"] == skill]
           for skill in sorted({r["skill"] for r in rows if r["kind"] == "implementation" and "skill" in r})},
    }.items():
        scored = [r for r in subset if not r.get("infrastructure_error")]
        eligible = [r for r in scored if r["kind"] != "verification" and r["first_grade"] == "fail"]
        metrics[label] = {
            "tickets": len(subset), "scored": len(scored),
            "first_pass": sum(r["first_grade"] == "pass" for r in scored),
            "final_pass": sum(r["grade"] == "pass" for r in scored),
            "recovery_candidates": len(eligible),
            "recovery_attempted": sum(r["attempt_count"] > 1 for r in eligible),
            "recovered": sum(r["grade"] == "pass" for r in eligible),
            "unchanged_repair_attempts": sum(r.get("unchanged_repair_attempts", 0) for r in scored),
        }
    grounded = [r["grounded_verification"] for r in rows if "grounded_verification" in r]
    metrics["verification_with_evidence"] = {
        "scored": len(grounded),
        "truncated": sum(row.get("finish_reason") == "length" for row in grounded),
        "correct_labels": sum(r["label_correct"] for r in grounded),
        "correct_source_attribution": sum(r["location_correct"] is True for r in grounded),
        "diagnosable_invalid": sum(r["location_correct"] is not None for r in grounded),
        "errors": [r["id"] for r in rows if "grounded_verification_error" in r],
    }
    metrics["infrastructure_errors"] = [r["id"] for r in rows if r.get("infrastructure_error")]
    return metrics, rows


def matched_training(paths):
    manifests = [load_json(path) for path in paths]
    for path, manifest in zip(paths, manifests):
        if (manifest.get("schema") != 1 or not manifest.get("result", {}).get("adapter_sha256")
                or not manifest.get("comparison")):
            raise ValueError(f"{path}: completed training provenance required")
    for path, manifest in zip(paths[1:], manifests[1:]):
        if manifest["comparison"] != manifests[0]["comparison"]:
            fields = sorted(key for key in manifest["comparison"].keys() | manifests[0]["comparison"].keys()
                            if manifest["comparison"].get(key) != manifests[0]["comparison"].get(key))
            raise ValueError(f"{path}: training differs in {', '.join(fields)}")
        if manifest["result"]["optimizer_steps"] != manifests[0]["result"]["optimizer_steps"]:
            raise ValueError(f"{path}: optimizer step count differs")
    return manifests


def training_arms(paths, comparison, configs):
    if comparison == "matched-model":
        return matched_training([Path(path) for path in paths])
    revisions = {cfg.get("base_revision") for cfg in configs}
    if None in revisions or "" in revisions or len(revisions) != 1:
        raise ValueError("adapter comparison requires the same explicit base_revision on every serving config")
    manifests = []
    for path in paths:
        if path == "base":
            manifests.append({"variant": "base"})
            continue
        manifest = load_json(Path(path))
        if (manifest.get("schema") != 1 or not manifest.get("result", {}).get("adapter_sha256")
                or not manifest.get("base_config_sha256")):
            raise ValueError(f"{path}: completed adapter provenance required")
        manifests.append(manifest)
    hashes = {m["base_config_sha256"] for m in manifests if "base_config_sha256" in m}
    if len(hashes) > 1:
        raise ValueError("adapter manifests use different base model configurations")
    return manifests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, action="append", required=True, help="One serving configuration per adapter")
    parser.add_argument("--training-provenance", action="append", required=True,
                        help="Training manifest per --config, or base in adapter-progress mode")
    parser.add_argument("--comparison", choices=("matched-model", "adapter-progress"), default="matched-model")
    parser.add_argument("--context-profile", choices=("short", "full", "both"), default="short")
    parser.add_argument("--verdict-max-tokens", type=int, default=384)
    parser.add_argument("--protocol", choices=("warm", "cold-repair", "one-shot"), default="warm")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=8192)
    args = parser.parse_args()
    if args.max_tokens < 1:
        parser.error("--max-tokens must be positive")
    ids = frozen_order(EVAL / "tickets")
    configs = [load_json(path) for path in args.config]
    if len(configs) != len(args.training_provenance) or len(configs) < 2:
        parser.error("provide at least two configs and one training manifest per config")
    try:
        training = training_arms(args.training_provenance, args.comparison, configs)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if len({cfg["name"] for cfg in configs}) != len(configs):
        parser.error("benchmark arms need distinct config names")
    if len({(cfg["base_url"], cfg["model"]) for cfg in configs}) != len(configs):
        parser.error("each arm needs a distinct endpoint/model pair")
    if any(not load_api_key(cfg) for cfg in configs):
        parser.error("set the API key for every endpoint before starting")
    if args.protocol == "warm" and any(not cfg.get("daemon", {}).get("mcp_argv") for cfg in configs):
        parser.error("every config needs daemon.mcp_argv")
    if any(cfg["daemon"] != configs[0]["daemon"] for cfg in configs):
        parser.error("use the same daemon commands for every endpoint")
    if args.verdict_max_tokens <= 0:
        parser.error("--verdict-max-tokens must be positive")
    flags = ["--verification-evidence", "--grounded-verification",
             "--verdict-max-tokens", str(args.verdict_max_tokens)]
    if args.protocol != "one-shot":
        flags += ["--repair-turns", "1"]
    if args.protocol == "warm":
        flags += ["--warm"]
    args.out.mkdir(parents=True, exist_ok=False)
    profiles = ("short", "full") if args.context_profile == "both" else (args.context_profile,)
    metadata = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "tickets": ids, "temperature": 0, "max_tokens": args.max_tokens,
        "protocol": args.protocol, "comparison": args.comparison, "verdict_max_tokens": args.verdict_max_tokens,
        "runner_flags": flags,
        "frozen_manifest_sha256": hashlib.sha256((EVAL / "tickets/FROZEN.json").read_bytes()).hexdigest(),
        "daemon_commands_sha256": hashlib.sha256(json.dumps(configs[0]["daemon"], sort_keys=True).encode()).hexdigest(),
        "context_hashes": {profile: hashlib.sha256((EVAL / "contexts" / f"{profile}.md").read_bytes()).hexdigest()
                           for profile in profiles},
        "runs": [],
    }
    for profile in profiles:
        for i, (cfg, provenance) in enumerate(zip(configs, training)):
            metadata["runs"].append({"name": cfg["name"], "model": cfg["model"], "profile": profile,
                                     "directory": f"arm-{i+1}-{profile}", "training": provenance})
    (args.out / "benchmark.json").write_text(json.dumps(metadata, indent=2) + "\n")

    scores, results = [], []
    protocols = {}
    for meta, config in zip(metadata["runs"], configs * len(profiles)):
        profile = meta["profile"]
        directory = args.out / meta["directory"]
        directory.mkdir()
        effective = {**config, "name": meta["directory"], "context": f"contexts/{profile}.md",
                     "temperature": 0, "max_tokens": args.max_tokens}
        # Only the runner process sees the endpoint config. Never copy its credentials to the run folder.
        with tempfile.TemporaryDirectory() as work:
            temp = Path(work) / "config.json"
            temp.write_text(json.dumps(effective))
            results_path = directory / "results.jsonl"
            subprocess.run([sys.executable, str(EVAL / "runner.py"), "--eval-dir", str(EVAL),
                            "--config", str(temp), "--out", str(results_path), *flags], check=True)
        protocol = load_json(Path(str(results_path) + ".protocol.json"))
        protocol.pop("model")
        if profile in protocols and protocol != protocols[profile]:
            raise ValueError(f"{directory}: effective evaluation protocol differs")
        protocols[profile] = protocol
        metrics, rows = summarize(results_path, ids)
        scores.append({**meta, **metrics})
        results.append(rows)
        (args.out / "scores.json").write_text(json.dumps(scores, indent=2) + "\n")
    pairs = []
    for left_index, left in enumerate(results):
        for right_index in range(left_index + 1, len(results)):
            right = results[right_index]
            first, second = scores[left_index], scores[right_index]
            if first["name"] != second["name"] and first["profile"] != second["profile"]:
                continue
            common = [(a, b) for a, b in zip(left, right) if not (a.get("infrastructure_error") or b.get("infrastructure_error"))]
            pairs.append({"left": scores[left_index]["name"], "right": scores[right_index]["name"],
                          "left_profile": first["profile"], "right_profile": second["profile"],
                          "first": dict(Counter(f"{a['first_grade']}/{b['first_grade']}" for a, b in common)),
                          "final": dict(Counter(f"{a['grade']}/{b['grade']}" for a, b in common))})
    (args.out / "paired.json").write_text(json.dumps(pairs, indent=2) + "\n")
    print(json.dumps(pairs))
    if any(s["infrastructure_errors"] or s["verification_with_evidence"]["errors"] for s in scores):
        raise SystemExit("Benchmark incomplete: infrastructure failures in scores.json")


if __name__ == "__main__":
    main()
