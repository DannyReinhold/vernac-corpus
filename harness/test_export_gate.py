#!/usr/bin/env python3
"""Regression test for the SFT export gate (v2, task-kind aware).

Guards against the corpus-review finding of 2026-12-06: a change ticket
whose solution was pre-staged (no in-session edit, patch hand-over claimed
in the final train-target response) must NOT be exported. The fixture is
the verbatim wr-tr-0001 record as of commit ef1eef0, before the
reclassification to verification runs.

Run: python3 harness/test_export_gate.py  (exit 0 = all assertions hold)
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import export_sft as gate  # noqa: E402

ROOT = gate.ROOT
FIXTURE = ROOT / "harness" / "fixtures" / "legacy-wr-tr-0001.json"


def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    msg = f"{status} {name}"
    if not cond and detail:
        msg += f" - {detail}"
    print(msg)
    return cond


def main() -> int:
    ok = True

    # 1) The regression case: legacy wr-tr-0001 (change ticket, pre-staged
    #    solution, no in-session edit, patch hand-over in the final response)
    #    must be blocked as a change ticket without a recorded edit.
    legacy = json.loads(FIXTURE.read_text())
    kind = gate.classify(legacy)
    ok &= check("legacy wr-tr-0001 classified as change ticket", kind == "change", f"got {kind!r}")
    good, reasons = gate.exportable(legacy)
    ok &= check("legacy wr-tr-0001 blocked by the gate", not good, "exported")
    ok &= check(
        "block reason names the missing in-session edit",
        any("without in-session edit" in r for r in reasons),
        "; ".join(reasons))
    ok &= check(
        "legacy final response is a patch hand-over (the dishonest train target)",
        "Handing over the patch" in legacy["steps"][-1]["content"],
        "fixture content changed; re-capture from ef1eef0")

    # 2) Positive and negative controls against the live repo records.
    records = {r.get("run_id"): r for r in gate.load_records()}

    def expect(name, run_id, exported):
        nonlocal ok
        r = records.get(run_id)
        if r is None:
            ok &= check(f"{name}: {run_id} present", False, "run not found")
            return
        good, reasons = gate.exportable(r)
        ok &= check(f"{name} ({run_id})", good == exported, "; ".join(reasons))

    expect("reframed verification run exported", "wr-tr-0001", True)
    expect("diagnosis run exported", "wr-tr-0013", True)
    expect("escalation run exported", "wr-tr-0022", True)
    expect("language verification run exported", "wr-tr-0031", True)
    expect("change reference run exported", "ref-warm-001", True)
    expect("flyway change reference run exported", "ref-mig-001", True)
    expect("excluded persistence run stays blocked", "wr-tr-0024", False)

    # 3) A synthetic change ticket without edits is also blocked.
    fake = json.loads(FIXTURE.read_text())
    fake["run_id"] = "regression-change-without-edit"
    fake["task_kind"] = "change"
    good, reasons = gate.exportable(fake)
    ok &= check("explicit change kind without edit also blocked", not good,
                "; ".join(reasons))

    exercises = {record["id"]: record for record in gate.load_exercises()}
    overlap = dict(exercises["exercise-lc-agg-001"], sft_export=True)
    good, reasons = gate.exercise_exportable(overlap)
    ok &= check("acceptance namespace blocked even when explicitly enabled",
                not good and any("harbor.mooring" in reason for reason in reasons),
                "; ".join(reasons))
    repair = exercises["exercise-repair-001"]
    good, reasons = gate.exercise_exportable(repair)
    ok &= check("verified repair exported", good, "; ".join(reasons))
    repair["real_verification"] = dict(repair["real_verification"], start_check={})
    good, reasons = gate.exercise_exportable(repair)
    ok &= check("repair without failing start blocked", not good, "; ".join(reasons))
    expect("real warm compiler repair exported", "ref-repair-001", True)

    runtime = exercises["exercise-behavior-event"]
    good, reasons = gate.exercise_exportable(runtime)
    ok &= check("runtime-verified BARE workflow exported", good, "; ".join(reasons))
    runtime["expected"] = dict(runtime["expected"], runtime_checks=["event.unsupported-claim"])
    good, reasons = gate.exercise_exportable(runtime)
    ok &= check("runtime workflow without named evidence blocked", not good, "; ".join(reasons))
    dto = exercises["exercise-lc-dto-001"]
    good, reasons = gate.exercise_exportable(dto)
    ok &= check("language drill with runtime evidence exported", good, "; ".join(reasons))

    overlay = exercises["exercise-gen4-invariant-02-repair"]
    good, reasons = gate.exercise_exportable(overlay)
    ok &= check("one-file repair can update a suite without rewriting the model", good, "; ".join(reasons))
    answer = json.loads(overlay["response"]["content"])
    answer["files"] = {**overlay["expected"]["start_files"], **answer["files"]}
    overbroad = dict(overlay, response={"content": json.dumps(answer)})
    good, reasons = gate.exercise_exportable(overbroad)
    ok &= check("overbroad repair blocked", not good, "; ".join(reasons))
    completion = exercises["exercise-bench-v4-complete-entity-crateallocation"]
    good, reasons = gate.exercise_exportable(completion)
    ok &= check("scaffold completion exported", good, "; ".join(reasons))
    answer = json.loads(completion["response"]["content"])
    answer["files"].update(completion["expected"]["start_files"])
    overbroad = dict(completion, response={"content": json.dumps(answer)})
    good, reasons = gate.exercise_exportable(overbroad)
    ok &= check("completion rewriting its scaffold blocked", not good, "; ".join(reasons))
    semantic = exercises["exercise-gen4-invariant-05-semantic-repair"]
    good, reasons = gate.exercise_exportable(semantic)
    ok &= check("semantic repair requires verified red scenarios", good, "; ".join(reasons))
    semantic["real_verification"] = dict(semantic["real_verification"], start_test={})
    good, reasons = gate.exercise_exportable(semantic)
    ok &= check("unverified semantic repair blocked", not good, "; ".join(reasons))
    verdict = exercises["exercise-gen4-event-01-valid"]
    verdict["context"] = dict(verdict["context"], user="Workspace contents removed.")
    good, reasons = gate.exercise_exportable(verdict)
    ok &= check("verification input must match captured workspace", not good, "; ".join(reasons))

    hard = exercises["exercise-gen6-query-0-0"]
    good, reasons = gate.exercise_exportable(hard)
    ok &= check("Gen 6 query with executed evidence exported", good, "; ".join(reasons))
    hard["real_verification"] = dict(hard["real_verification"], transcript=None)
    good, reasons = gate.exercise_exportable(hard)
    ok &= check("Gen 6 implementation without runtime transcript blocked", not good, "; ".join(reasons))

    print("ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
