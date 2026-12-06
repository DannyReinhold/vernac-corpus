#!/usr/bin/env python3
"""Validates the corpus: task schema, duplicates, split hygiene,
worker-run integrity, reference paths and SFT-export eligibility."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
TRAIN = ROOT / "data" / "train"
REFERENCE = ROOT / "data" / "reference"

VERIFIED_EXECUTIONS = {"daemon_verified", "daemon_verified+postgres_verified", "daemon_verified+postgres_verified+flyway_verified"}


def main() -> int:
    try:
        import jsonschema
    except ImportError:
        print("pip install jsonschema", file=sys.stderr)
        return 2

    failures = []

    # --- tasks + solutions ---------------------------------------------
    schema = json.loads((ROOT / "schema" / "task.schema.json").read_text())
    ids = []
    for task_file in sorted(TASKS.glob("*/task.json")):
        data = json.loads(task_file.read_text())
        try:
            jsonschema.validate(data, schema)
        except jsonschema.ValidationError as e:
            failures.append(f"{task_file}: {e.message}")
            continue
        ids.append(data["id"])
        sol = ROOT / "solutions" / data["id"]
        if not (sol / "main").is_dir():
            failures.append(f"{data['id']}: missing solutions/<id>/main")
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        failures.append(f"duplicate task ids: {sorted(dupes)}")

    # --- worker runs + reference runs ---------------------------------
    records = []
    for pattern, base in ((TRAIN / "worker-runs-*.jsonl", "data/train"),
                          (REFERENCE / "*.jsonl", "data/reference")):
        for f in sorted(ROOT.joinpath(base).glob(pattern.name)):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError as e:
                    failures.append(f"{f}: line {n}: invalid JSON: {e}")
                    continue
                r["_file"] = str(f.relative_to(ROOT))
                records.append(r)

    seen = {}
    for r in records:
        rid = r.get("run_id")
        if not rid:
            failures.append(f"{r['_file']}: record without run_id")
            continue
        if rid in seen:
            failures.append(f"duplicate run_id {rid} in {seen[rid]} and {r['_file']}")
        seen[rid] = r["_file"]

        ref = (r.get("final_patch") or {}).get("solution_ref")
        if not ref:
            failures.append(f"{rid}: missing final_patch.solution_ref")
        elif not (ROOT / ref).exists():
            failures.append(f"{rid}: solution_ref does not exist in the repo: {ref}")

        steps = r.get("steps") or []
        has_call = any(s.get("type") == "tool_call" for s in steps)
        has_result = any(s.get("type") == "tool_result" for s in steps)
        if not has_call or not has_result:
            failures.append(f"{rid}: run has no tool_call/tool_result steps")

        if r.get("sft_export") is False:
            if not r.get("verification_note"):
                failures.append(f"{rid}: excluded from SFT but no verification_note")
        else:
            if r.get("execution") not in VERIFIED_EXECUTIONS:
                failures.append(f"{rid}: not SFT-exportable, execution is {r.get('execution')!r}")
            acc = r.get("acceptance") or {}
            if not acc.get("executed_scenarios", 0) > 0:
                failures.append(f"{rid}: zero executed scenarios, never counts as success")
            if not r.get("replay"):
                failures.append(f"{rid}: SFT-exportable run without replay provenance block")

    approved = [r for r in records if r.get("sft_export") is not False]
    excluded = [r for r in records if r.get("sft_export") is False]
    print(f"checked {len(ids)} tasks, {len(records)} worker-run records "
          f"({len(approved)} SFT-approved, {len(excluded)} excluded)")
    for f in failures:
        print(f"FAIL {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
