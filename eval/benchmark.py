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
        }
    grounded = [r["grounded_verification"] for r in rows if "grounded_verification" in r]
    metrics["verification_with_evidence"] = {
        "scored": len(grounded),
        "correct_labels": sum(r["label_correct"] for r in grounded),
        "correct_source_attribution": sum(r["location_correct"] is True for r in grounded),
        "diagnosable_invalid": sum(r["location_correct"] is not None for r in grounded),
        "errors": [r["id"] for r in rows if "grounded_verification_error" in r],
    }
    metrics["infrastructure_errors"] = [r["id"] for r in rows if r.get("infrastructure_error")]
    return metrics, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, action="append", required=True, help="One serving configuration per adapter")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=8192)
    args = parser.parse_args()
    if args.max_tokens < 1:
        parser.error("--max-tokens must be positive")
    ids = frozen_order(EVAL / "tickets")
    configs = [load_json(path) for path in args.config]
    if any(not load_api_key(cfg) for cfg in configs):
        parser.error("set the API key for every endpoint before starting")
    if any(not cfg.get("daemon", {}).get("mcp_argv") for cfg in configs):
        parser.error("every config needs daemon.mcp_argv")
    if any(cfg["daemon"] != configs[0]["daemon"] for cfg in configs):
        parser.error("use the same daemon commands for every endpoint")
    args.out.mkdir(parents=True, exist_ok=False)
    metadata = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "tickets": ids, "temperature": 0, "max_tokens": args.max_tokens,
        "protocol": "BARE with workspace files, one warm recovery turn",
        "short_context_sha256": hashlib.sha256((EVAL / "contexts/short.md").read_bytes()).hexdigest(),
        "runs": [],
    }
    for i, cfg in enumerate(configs):
        metadata["runs"].append({"name": cfg["name"], "model": cfg["model"], "directory": f"arm-{i+1}"})
    (args.out / "benchmark.json").write_text(json.dumps(metadata, indent=2) + "\n")

    scores, results = [], []
    for meta, config in zip(metadata["runs"], configs):
        directory = args.out / meta["directory"]
        directory.mkdir()
        effective = {**config, "name": meta["directory"], "context": "contexts/short.md",
                     "temperature": 0, "max_tokens": args.max_tokens}
        # Only the runner process sees the endpoint config. Never copy its credentials to the run folder.
        with tempfile.TemporaryDirectory() as work:
            temp = Path(work) / "config.json"
            temp.write_text(json.dumps(effective))
            results_path = directory / "results.jsonl"
            subprocess.run([sys.executable, str(EVAL / "runner.py"), "--eval-dir", str(EVAL),
                            "--config", str(temp), "--out", str(results_path), "--warm",
                            "--repair-turns", "1", "--verification-evidence", "--grounded-verification"], check=True)
        metrics, rows = summarize(results_path, ids)
        scores.append({**meta, **metrics})
        results.append(rows)
        (args.out / "scores.json").write_text(json.dumps(scores, indent=2) + "\n")
    pairs = []
    for left_index, left in enumerate(results):
        for right_index in range(left_index + 1, len(results)):
            right = results[right_index]
            common = [(a, b) for a, b in zip(left, right) if not (a.get("infrastructure_error") or b.get("infrastructure_error"))]
            pairs.append({"left": scores[left_index]["name"], "right": scores[right_index]["name"],
                          "first": dict(Counter(f"{a['first_grade']}/{b['first_grade']}" for a, b in common)),
                          "final": dict(Counter(f"{a['grade']}/{b['grade']}" for a, b in common))})
    (args.out / "paired.json").write_text(json.dumps(pairs, indent=2) + "\n")
    print(json.dumps(pairs))
    if any(s["infrastructure_errors"] or s["verification_with_evidence"]["errors"] for s in scores):
        raise SystemExit("Benchmark incomplete: infrastructure failures in scores.json")


if __name__ == "__main__":
    main()
