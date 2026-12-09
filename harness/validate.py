#!/usr/bin/env python3
"""Validates the corpus: task schema, duplicates, split hygiene,
worker-run integrity, exercise integrity (incl. one-shot protocol
drills), reference paths and SFT-export eligibility."""
import json
import pathlib
import sys

from export_sft import VERIFIED_EXECUTIONS, scoped_evidence_issues, verdict_workspace_issues, workflow_evidence_issues

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
TRAIN = ROOT / "data" / "train"
REFERENCE = ROOT / "data" / "reference"

ONE_SHOT_KINDS = {"one-shot-eval-protocol", "one-shot-verdict-protocol"}


def check_exercise(r, failures):
    eid = r.get("id")
    for field in ("kind", "split", "vernac_version", "focus", "context",
                  "expected", "execution", "anonymization_review"):
        if field not in r:
            failures.append(f"{eid}: missing field {field}")

    if r.get("execution") == "not_applicable":
        # honest decision drill without an executable model target
        if not r.get("verification_note"):
            failures.append(f"{eid}: not_applicable exercise without verification_note")
    elif r.get("sft_export") is not False:
        if r.get("execution") not in VERIFIED_EXECUTIONS:
            failures.append(f"{eid}: not SFT-exportable, execution is {r.get('execution')!r}")
        if r.get("verified") is not True:
            failures.append(f"{eid}: SFT-exportable exercise without verified: true")
        if not r.get("verification_note"):
            failures.append(f"{eid}: SFT-exportable exercise without verification_note")
        if not r.get("real_verification"):
            failures.append(f"{eid}: SFT-exportable exercise without real_verification block")

    tk = r.get("task_kind") or ""
    if tk.endswith("-bare"):
        short_context = (ROOT / "eval" / "contexts" / "short.md").read_text().strip()
        context = r.get("context") or {}
        if context.get("system") != short_context or "\n\n# Task\n\n" in context.get("user", ""):
            failures.append(f"{eid}: BARE record must use separate short system and ticket messages")
        tk = tk.removesuffix("-bare")
    expected = r.get("expected") or {}
    answer_text = (r.get("response") or {}).get("content") or expected.get("answer_json")

    if tk == "workflow-implementation":
        failures.extend(f"{eid}: {issue}" for issue in workflow_evidence_issues(r))
    elif tk in ONE_SHOT_KINDS:
        if not (r.get("context") or {}).get("user"):
            failures.append(f"{eid}: one-shot record without context.user (the composed prompt)")
        if not (r.get("response") or {}).get("content"):
            failures.append(f"{eid}: one-shot record without response.content")
        try:
            answer = json.loads(answer_text)
        except Exception:
            failures.append(f"{eid}: one-shot answer is not valid JSON")
            answer = None
        if answer is not None:
            if tk == "one-shot-eval-protocol":
                files = answer.get("files")
                if not isinstance(files, dict) or not files:
                    failures.append(f"{eid}: eval-protocol answer has no files object")
                else:
                    evidence = r.get("real_verification") or {}
                    if eid.startswith(("exercise-lc-", "exercise-repair-", "exercise-gen4-", "exercise-gen5-", "exercise-gen6-", "exercise-impl-", "exercise-bench-")):
                        failures.extend(f"{eid}: {issue}" for issue in scoped_evidence_issues(r, files))
                    needs_suite = evidence.get("scope") not in {"model_only", "model_and_runtime"}
                    if evidence.get("scope") not in {"repair_overlay", "completion_overlay"} and (expected.get("solution") not in files.values()
                            or needs_suite and expected.get("scenarios") not in files.values()):
                        failures.append(f"{eid}: eval-protocol answer does not contain the expected solution/scenarios verbatim")
                    for p in files:
                        if not (p.startswith("src/main/vernac/") or p.startswith("src/test/vernac/")):
                            failures.append(f"{eid}: eval-protocol answer has a path outside src/*/vernac: {p}")
            elif tk == "one-shot-verdict-protocol":
                if eid.startswith(("exercise-gen4-", "exercise-bench-")):
                    failures.extend(f"{eid}: {issue}" for issue in verdict_workspace_issues(r))
                verdict = answer.get("verdict")
                if verdict not in ("valid", "invalid"):
                    failures.append(f"{eid}: verdict-protocol answer has verdict {verdict!r}")
                else:
                    rv = r.get("real_verification") or {}
                    chk = rv.get("check") or {}
                    if verdict == "valid":
                        if chk.get("valid") is not True:
                            failures.append(f"{eid}: verdict valid but captured check is not valid")
                        outcomes = (rv.get("test") or {}).get("outcomes") or {}
                        if not outcomes or any(v != "PASSED" for v in outcomes.values()):
                            failures.append(f"{eid}: verdict valid but captured test outcomes are not all PASSED")
                    else:
                        if chk.get("valid") is not False or not chk.get("diagnostics"):
                            failures.append(f"{eid}: verdict invalid but captured check does not show a real failure")
                        if not answer.get("root_cause"):
                            failures.append(f"{eid}: verdict invalid without root_cause")
    else:
        # classic exercise: executable target needs solution + scenarios
        if r.get("execution") in VERIFIED_EXECUTIONS and not (expected.get("solution") and expected.get("scenarios")):
            failures.append(f"{eid}: daemon_verified exercise without expected.solution/scenarios")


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

    # --- exercises ------------------------------------------------------
    ex_records = []
    for f in sorted(TRAIN.glob("exercises-*.jsonl")):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                failures.append(f"{f}: line {n}: invalid JSON: {e}")
                continue
            r["_file"] = str(f.relative_to(ROOT))
            ex_records.append(r)

    ex_seen = {}
    for r in ex_records:
        eid = r.get("id")
        if not eid:
            failures.append(f"{r['_file']}: exercise without id")
            continue
        if eid in ex_seen:
            failures.append(f"duplicate exercise id {eid} in {ex_seen[eid]} and {r['_file']}")
        ex_seen[eid] = r["_file"]
        check_exercise(r, failures)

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

        for s in steps:
            if s.get("type") != "tool_result":
                continue
            content = s.get("content")
            if content is None or (isinstance(content, str) and not content.strip()) or content == {}:
                failures.append(f"{rid}: empty tool_result content for tool {s.get('tool')!r} (an empty tool result teaches the model to accept silent no-op tools)")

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
    ex_approved = [r for r in ex_records if r.get("sft_export") is not False]
    print(f"checked {len(ids)} tasks, {len(records)} worker-run records "
          f"({len(approved)} SFT-approved, {len(excluded)} excluded), "
          f"{len(ex_records)} exercise records ({len(ex_approved)} SFT-approved)")
    for f in failures:
        print(f"FAIL {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())