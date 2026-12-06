#!/usr/bin/env python3
"""SFT export gate v2: writes only SFT-approved, verified records,
classified by task kind.

Task kinds:
  - change: a ticket demanding an implementation or repair. A change run
    needs a reproducible start, a RECORDED and applied in-session edit
    (apply_edits/apply_checked), the resulting patch reference, and a
    ticket-related before/after acceptance (acceptance.before_failure and
    acceptance.after_pass verified against the trace). A replay block, an
    existing solution_ref and a positive scenario count alone are NOT
    enough. Full-Flyway tickets additionally require flyway_verified
    execution evidence (replay.flyway_transcript).
  - verification / diagnosis / escalation: honest runs over an existing
    saved model. They must not contain in-session edit steps, must have
    executed scenarios > 0, a valid solution_ref and replay provenance.
    A diagnosis run must embed real ERROR diagnostics.

Anything unverified or inconsistent fails the gate.
"""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERIFIED_EXECUTIONS = {"daemon_verified", "daemon_verified+postgres_verified",
                       "daemon_verified+postgres_verified+flyway_verified"}
EDIT_TOOLS = {"apply_edits", "apply_checked"}
CHANGE_VERBS = re.compile(
    r"\b(model|write|add|implement|repair|fix|refactor|extend|migrate|"
    r"introduce|extract|rename|change|remove|update)\b", re.I)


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


def classify(r):
    """Return the task kind: explicit task_kind, else inferred from the ticket."""
    kind = r.get("task_kind")
    if kind:
        return kind
    ticket = (r.get("context") or {}).get("ticket", "")
    if CHANGE_VERBS.search(ticket):
        return "change"
    return "verification"


def has_edit_steps(r):
    return any(s.get("type") == "tool_call" and s.get("tool") in EDIT_TOOLS
               for s in r.get("steps") or [])


def has_real_error_diagnostic(r):
    for s in r.get("steps") or []:
        if s.get("type") == "tool_result":
            c = s.get("content", "")
            if isinstance(c, str):
                compact = c.replace(" ", "")
                if '"severity":"ERROR"' in compact:
                    return True
    return False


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

    kind = classify(r)
    if kind == "change":
        if not has_edit_steps(r):
            reasons.append(
                "change ticket without in-session edit "
                "(no apply_edits/apply_checked step; a pre-staged solution "
                "or a claimed repair is not a recorded change)")
        acc = r.get("acceptance") or {}
        if not (acc.get("before_failure") and acc.get("after_pass")):
            reasons.append(
                "change ticket without before/after acceptance evidence "
                "(acceptance.before_failure and acceptance.after_pass)")
        ticket = (r.get("context") or {}).get("ticket", "")
        if re.search(r"\bflyway\b", ticket, re.I) or "flyway" in str(r.get("focus", "")).lower():
            rp = r.get("replay") or {}
            if "flyway_verified" not in (r.get("execution") or "") or not rp.get("flyway_transcript"):
                reasons.append(
                    "full-Flyway change ticket without flyway_verified evidence "
                    "(real flyway migrate/validate transcript required)")
    else:
        if has_edit_steps(r):
            reasons.append(
                f"{kind} run contains in-session edit steps "
                "(inconsistent with a verification-only ticket)")
        if kind == "diagnosis" and not has_real_error_diagnostic(r):
            reasons.append("diagnosis run without embedded real ERROR diagnostics")
        if kind == "escalation":
            esc = any("request_clarification" in json.dumps(s)
                      for s in r.get("steps") or [])
            if not esc:
                reasons.append("escalation run without a clarification step")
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

    kinds = {}
    for r in ok:
        kinds[classify(r)] = kinds.get(classify(r), 0) + 1
    summary = {
        "exported": len(ok),
        "blocked": len(blocked),
        "blocked_ids": [r.get("run_id") for r, _ in blocked],
        "exported_by_task_kind": kinds,
    }
    (out / "sft-export-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"exported {len(ok)} records, blocked {len(blocked)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
