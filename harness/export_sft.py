#!/usr/bin/env python3
"""SFT export gate: writes only SFT-approved, verified worker-run records.

A record is exported only if:
  - sft_export is not False
  - execution is a verified execution (daemon_verified [+ postgres_verified])
  - acceptance.executed_scenarios > 0 (zero executed scenarios never count)
  - final_patch.solution_ref exists in the repository
Anything else fails the gate. Nothing unverified is ever exported.
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERIFIED_EXECUTIONS = {"daemon_verified", "daemon_verified+postgres_verified"}


def load_records():
    records = []
    for base, pattern in ((ROOT / "data" / "train", "worker-runs-*.jsonl"),
                          (ROOT / "data" / "reference", "*.jsonl")):
        if not base.is_dir():
            continue
        for f in sorted(base.glob(pattern)):
            for line in f.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    r["_source"] = str(f.relative_to(ROOT))
                    records.append(r)
    return records


def exportable(r):
    reasons = []
    if r.get("sft_export") is False:
        reasons.append("sft_export=false")
    if r.get("execution") not in VERIFIED_EXECUTIONS:
        reasons.append(f"execution={r.get('execution')!r}")
    if not (r.get("acceptance") or {}).get("executed_scenarios", 0) > 0:
        reasons.append("zero executed scenarios")
    ref = (r.get("final_patch") or {}).get("solution_ref")
    if not ref or not (ROOT / ref).exists():
        reasons.append(f"invalid solution_ref {ref!r}")
    if not r.get("replay"):
        reasons.append("no replay provenance")
    return (not reasons), reasons


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output directory for the SFT export")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    ok, blocked = [], []
    for r in load_records():
        good, reasons = exportable(r)
        if good:
            ok.append(r)
        else:
            blocked.append((r, reasons))

    for r, reasons in blocked:
        print(f"BLOCKED {r.get('run_id')}: {'; '.join(reasons)}")

    for r in ok:
        r.pop("_source", None)
    (out / "worker-runs-sft.jsonl").write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ok))

    summary = {
        "exported": len(ok),
        "blocked": len(blocked),
        "blocked_ids": [r.get("run_id") for r, _ in blocked],
    }
    (out / "sft-export-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"exported {len(ok)} records, blocked {len(blocked)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
