#!/usr/bin/env python3
"""SFT export gate v2: writes only SFT-approved, verified records,
classified by task kind.

Task kinds (worker/reference runs):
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

Exercises (data/train/exercises-*.jsonl) are exported as well:
  - classic drills and one-shot eval-protocol drills need
    execution in VERIFIED_EXECUTIONS, verified: true and a parseable
    answer protocol (answer_json / response.content) where present.
  - one-shot verdict drills additionally need a verdict consistent with
    the embedded real_verification capture.

Anything unverified or inconsistent fails the gate.
"""
import argparse
from functools import lru_cache
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERIFIED_EXECUTIONS = {"compiler_verified+runtime_verified", "compiler_verified+http_verified", "compiler_verified+module_verified", "compiler_verified+postgres_verified+flyway_verified", "daemon_verified", "daemon_verified+postgres_verified",
                       "daemon_verified+postgres_verified+flyway_verified"}
EDIT_TOOLS = {"apply_edits", "apply_checked"}
ONE_SHOT_KINDS = {"one-shot-eval-protocol", "one-shot-verdict-protocol"}
CHANGE_VERBS = re.compile(
    r"\b(model|write|add|implement|repair|fix|refactor|extend|migrate|"
    r"introduce|extract|rename|change|remove|update)\b", re.I)


NAMESPACE = re.compile(r"(?:^namespace |^Namespace: )([A-Za-z0-9_.]+)", re.M)


def declared_namespaces(value):
    if isinstance(value, str):
        if value.startswith("{"):
            try:
                return declared_namespaces(json.loads(value))
            except json.JSONDecodeError:
                pass
        return {match.rstrip(".") for match in NAMESPACE.findall(value)}
    if isinstance(value, dict):
        value = value.values()
    elif not isinstance(value, list):
        return set()
    return {namespace for child in value for namespace in declared_namespaces(child)}


@lru_cache(maxsize=1)
def acceptance_namespaces():
    return {
        namespace
        for path in (ROOT / "eval" / "tickets").glob("ev-acc-*.json")
        for namespace in declared_namespaces(json.loads(path.read_text())["ticket"])
    }


def holdout_issues(record):
    shared = declared_namespaces(record) & acceptance_namespaces()
    return [f"namespace shared with frozen acceptance tickets: {', '.join(sorted(shared))}"] if shared else []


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


def load_exercises():
    records = []
    ex_dir = ROOT / "data" / "train"
    for f in sorted(ex_dir.glob("exercises-*.jsonl")):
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
    reasons = holdout_issues(r)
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
    reasons.extend(replay_evidence_issues(r.get("replay")))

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
            tr = rp.get("flyway_transcript")
            if "flyway_verified" not in (r.get("execution") or "") or not tr:
                reasons.append(
                    "full-Flyway change ticket without flyway_verified evidence "
                    "(real flyway migrate/validate transcript required)")
            elif not (ROOT / tr).is_file():
                reasons.append(f"flyway transcript file missing: {tr}")
            else:
                tr_text = (ROOT / tr).read_text(errors="replace")
                if "READERR" in tr_text or len(tr_text) < 500:
                    reasons.append(
                        f"flyway transcript is a placeholder or truncated: {tr}")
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


def replay_evidence_issues(rp):
    """Replay evidence must actually exist and must not be a READERR
    placeholder (a committed error marker instead of file content)."""
    issues = []
    for key, val in (rp or {}).items():
        if isinstance(val, str) and val.startswith("data/"):
            p = ROOT / val
            if not p.is_file():
                issues.append(f"replay.{key}: missing file {val}")
            else:
                head = p.read_text(errors="replace")[:2000]
                if "READERR" in head:
                    issues.append(f"replay.{key}: READERR placeholder instead of content ({val})")
    return issues


def workflow_evidence_issues(record):
    expected = record.get("expected") or {}
    evidence = record.get("real_verification") or {}
    transcript = evidence.get("transcript")
    if not isinstance(transcript, str) or not transcript.startswith("data/evidence/"):
        return ["workflow implementation missing a corpus verification transcript"]
    transcript_path = ROOT / transcript
    if not transcript_path.is_file():
        return ["workflow implementation transcript missing"]
    transcript = transcript_path.read_text()
    if "PASS:" not in transcript:
        return ["workflow implementation transcript without a passing result"]
    if record.get("execution") == "compiler_verified+runtime_verified":
        issues = runtime_evidence_issues(record)
        if issues:
            return issues
    try:
        answer = json.loads(record["response"]["content"])
    except (KeyError, TypeError, json.JSONDecodeError):
        return ["workflow implementation answer is not valid JSON"]
    files = expected.get("files")
    if not isinstance(files, dict) or not files or answer != {"files": files}:
        return ["workflow implementation answer differs from expected files"]
    fixtures = expected.get("fixture_files")
    if not isinstance(fixtures, dict) or fixtures.keys() != files.keys():
        return ["workflow implementation missing fixture paths"]
    for path, fixture in fixtures.items():
        if isinstance(fixture, str) and fixture.startswith("data/evidence/"):
            source = ROOT / fixture
            if source.is_file() and source.read_text() == files[path]:
                continue
        return [f"workflow implementation file differs from replay fixture: {path}"]
    return []


def runtime_evidence_issues(record):
    transcript = (record.get("real_verification") or {}).get("transcript")
    if not isinstance(transcript, str) or not transcript.startswith("data/evidence/"):
        return ["runtime verification needs a corpus transcript"]
    path = ROOT / transcript
    if not path.is_file():
        return ["runtime verification transcript missing"]
    named_checks = (record.get("expected") or {}).get("runtime_checks") or []
    lines = path.read_text().splitlines()
    passed = {line.removeprefix("PASS: ") for line in lines
              if line.startswith("PASS: ")}
    if record.get("id", "").startswith(("exercise-gen6-", "exercise-impl-")):
        digests = (record["real_verification"].get("file_sha256") or {})
        models = [digest for name, digest in digests.items() if name.startswith("src/main/")]
        if len(models) != 1 or f'MODEL: {record["id"]} {models[0]}' not in lines:
            return ["runtime evidence does not match the implementation model hash"]
    if not named_checks or not set(named_checks) <= passed:
        return ["runtime verification missing named check results"]
    return []


def file_digests(files):
    return {path: hashlib.sha256(source.encode()).hexdigest() for path, source in files.items()}


def workspace_matches_prompt(record, files):
    prompt = (record.get("context") or {}).get("user", "")
    return files and all(f"File: {path}\n```vernac\n{body}```" in prompt
                         for path, body in files.items())


def verdict_workspace_issues(record):
    files = (record.get("expected") or {}).get("workspace_files") or {}
    evidence = record.get("real_verification") or {}
    if not workspace_matches_prompt(record, files) or evidence.get("file_sha256") != file_digests(files):
        return ["verification input differs from replayed workspace"]
    return []


def scoped_evidence_issues(record, files):
    evidence = record.get("real_verification") or {}
    scope = evidence.get("scope")
    if scope not in {"model_only", "model_and_runtime", "model_and_scenarios", "repair_overlay", "completion_overlay"}:
        return ["invalid or missing scoped verification"]
    if (evidence.get("check") or {}).get("valid") is not True:
        return ["scoped verification needs a passing model check"]
    if scope == "repair_overlay" or record.get("id", "").startswith("exercise-repair-"):
        start = evidence.get("start_check") or {}
        compiler_failure = start.get("valid") is False and any(
            diagnostic.get("severity") == "ERROR" for diagnostic in start.get("diagnostics", [])
        )
        test = evidence.get("start_test") or {}
        scenario_failure = scope == "repair_overlay" and start.get("valid") is True and (
            any(status == "FAILED" for status in (test.get("outcomes") or {}).values())
            or test.get("phase") == "java_compile" and bool(test.get("diagnostics"))
        )
        if not (compiler_failure or scenario_failure):
            return ["repair needs a captured failing check or scenario"]
    if scope == "repair_overlay":
        start_files = (record.get("expected") or {}).get("start_files") or {}
        if not workspace_matches_prompt(record, start_files) or evidence.get("start_file_sha256") != file_digests(start_files):
            return ["repair input differs from replayed starting workspace"]
        if not files.keys() < start_files.keys() or any(start_files[path] == body for path, body in files.items()):
            return ["repair must return only the changed subset of existing files"]
        files = {**start_files, **files}
    if scope == "completion_overlay":
        start_files = (record.get("expected") or {}).get("start_files") or {}
        if (not workspace_matches_prompt(record, start_files)
                or evidence.get("start_file_sha256") != file_digests(start_files)):
            return ["completion input differs from replayed starting workspace"]
        if not files or files.keys() & start_files.keys():
            return ["completion must add files without rewriting the existing workspace"]
        files = {**start_files, **files}
    digests = file_digests(files)
    if evidence.get("file_sha256") != digests:
        return ["answer files differ from independently verified files"]
    scenario_ids = (record.get("expected") or {}).get("scenario_ids") or []
    outcomes = (evidence.get("test") or {}).get("outcomes") or {}
    if record.get("id", "").startswith(("exercise-gen6-", "exercise-impl-")) and not evidence.get("transcript"):
        return ["implementation needs executed behavior evidence"]
    if scope == "model_and_scenarios" and evidence.get("transcript"):
        issues = runtime_evidence_issues(record)
        if issues:
            return issues
    if scope in {"model_only", "model_and_runtime"}:
        if outcomes or scenario_ids or any(path.startswith("src/test/vernac/") for path in files):
            return ["verification without a Vernac suite carries scenario claims"]
        if scope == "model_and_runtime":
            return runtime_evidence_issues(record)
    elif (not scenario_ids or {key.rsplit(".", 1)[-1] for key in outcomes} != set(scenario_ids)
          or any(status != "PASSED" for status in outcomes.values())):
        return ["missing or failing scoped scenario evidence"]
    return []


def exercise_exportable(r):
    reasons = holdout_issues(r)
    if r.get("sft_export") is False:
        reasons.append("sft_export=false")
    if r.get("execution") == "not_applicable":
        # honest decision drill without an executable model target; the
        # record must state that explicitly
        if not r.get("verification_note"):
            reasons.append("not_applicable exercise without verification_note")
        return (not reasons), reasons
    if r.get("execution") not in VERIFIED_EXECUTIONS:
        reasons.append(f"execution={r.get('execution')!r}")
    if r.get("verified") is not True:
        reasons.append("verified is not true")
    tk = r.get("task_kind") or ""
    if tk.endswith("-bare"):
        short_context = (ROOT / "eval" / "contexts" / "short.md").read_text().strip()
        context = r.get("context") or {}
        if context.get("system") != short_context or "\n\n# Task\n\n" in context.get("user", ""):
            reasons.append("BARE record must use separate short system and ticket messages")
        tk = tk.removesuffix("-bare")
    if tk == "workflow-implementation":
        reasons.extend(workflow_evidence_issues(r))
    expected = r.get("expected") or {}
    answer_text = (r.get("response") or {}).get("content") or expected.get("answer_json")
    if tk in ONE_SHOT_KINDS:
        if not (r.get("context") or {}).get("user"):
            reasons.append("one-shot record without context.user")
        if not (r.get("response") or {}).get("content"):
            reasons.append("one-shot record without response.content")
        try:
            answer = json.loads(answer_text)
        except Exception:
            answer = None
            reasons.append("one-shot answer is not valid JSON")
        if answer is not None:
            if tk == "one-shot-eval-protocol":
                files = answer.get("files")
                if not isinstance(files, dict) or not files:
                    reasons.append("eval-protocol answer has no files object")
                elif r.get("id", "").startswith(("exercise-lc-", "exercise-repair-", "exercise-gen4-", "exercise-gen5-", "exercise-gen6-", "exercise-impl-", "exercise-bench-")):
                    reasons.extend(scoped_evidence_issues(r, files))
            elif tk == "one-shot-verdict-protocol":
                if r.get("id", "").startswith(("exercise-gen4-", "exercise-bench-")):
                    reasons.extend(verdict_workspace_issues(r))
                verdict = answer.get("verdict")
                if verdict not in ("valid", "invalid"):
                    reasons.append(f"verdict-protocol answer has verdict {verdict!r}")
                else:
                    rv = r.get("real_verification") or {}
                    chk = rv.get("check") or {}
                    if verdict == "valid" and (chk.get("valid") is not True
                                               or not all(v == "PASSED" for v in ((rv.get("test") or {}).get("outcomes") or {}).values())):
                        reasons.append("verdict valid without a green captured check/test")
                    if verdict == "invalid" and (chk.get("valid") is not False or not chk.get("diagnostics") or not answer.get("root_cause")):
                        reasons.append("verdict invalid without a captured failure/root_cause")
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

    ex_ok, ex_blocked = [], []
    for r in load_exercises():
        good, reasons = exercise_exportable(r)
        if good:
            ex_ok.append(r)
        else:
            ex_blocked.append((r, reasons))

    for r, reasons in ex_blocked:
        print(f"BLOCKED {r.get('id')}: {'; '.join(reasons)}")

    for r in ok:
        r.pop("_source", None)
    (out / "worker-runs-sft.jsonl").write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ok))

    for r in ex_ok:
        r.pop("_source", None)
    (out / "exercises-sft.jsonl").write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ex_ok))

    kinds = {}
    for r in ok:
        kinds[classify(r)] = kinds.get(classify(r), 0) + 1
    ex_kinds = {}
    for r in ex_ok:
        k = r.get("task_kind") or ""
        if not k:
            k = "not_applicable-decision-drill" if r.get("execution") == "not_applicable" else "classic-exercise"
        ex_kinds[k] = ex_kinds.get(k, 0) + 1
    summary = {
        "exported": len(ok),
        "blocked": len(blocked),
        "blocked_ids": [r.get("run_id") for r, _ in blocked],
        "exported_by_task_kind": kinds,
        "exercises_exported": len(ex_ok),
        "exercises_blocked": len(ex_blocked),
        "exercises_blocked_ids": [r.get("id") for r, _ in ex_blocked],
        "exercises_by_task_kind": ex_kinds,
    }
    (out / "sft-export-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"exported {len(ok)} worker/reference records, blocked {len(blocked)}; "
          f"exported {len(ex_ok)} exercises, blocked {len(ex_blocked)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())