"""Run an external release suite or a public learning probe against independent checks."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import tempfile

from feedback import diagnostic_entries
from runner import expand_cfg_paths, live_answer, load_json, materialize, parse_answer, run_cmd

LEVELS = ("bounded", "scaffold", "free")


def validate(case):
    if set(case["levels"]) != set(LEVELS) or not case["checks"] or not case["scenario_ids"]:
        raise ValueError(f"{case['id']}: three task levels and independent scenarios are required")
    protected = set(case["checks"])
    if any(not p.startswith("src/test/vernac/") for p in protected):
        raise ValueError("independent suite files must be test files")
    if len(case["references"]) < 2 or not case["mutants"]:
        raise ValueError(f"{case['id']}: provide alternative correct solutions and at least one mutant")
    for level in case["levels"].values():
        editable = set(level["editable"])
        if not editable or any(not p.startswith("src/main/vernac/") for p in editable):
            raise ValueError("editable paths must be model files")
        if protected & (editable | level["start"].keys()):
            raise ValueError("protected test paths cannot appear in the model workspace")
        if set(level["reference"]) - editable:
            raise ValueError("level reference must write only permitted files")


def grade(files, case, cfg):
    with tempfile.TemporaryDirectory(prefix="vernac-readiness-") as work:
        materialize(work, {**files, **case["checks"]})
        evidence = {}
        for op in ("check", "test"):
            status, out = run_cmd(cfg["daemon"][op].replace("{ws}", shlex.quote(work)))
            doc = diagnostic_entries(out)
            if not doc and op == "test" and status == 0:
                raise RuntimeError("ScenarioCli did not return structured test outcomes")
            if status and status not in (1, 2):
                raise RuntimeError(f"{op} infrastructure failure ({status}): {out[-500:]}")
            if status and not doc:
                raise RuntimeError(f"{op} failed without structured evidence: {out[-500:]}")
            evidence[op] = doc
            if status:
                return False, evidence
        outcomes = evidence["test"].get("outcomes", {})
        if not set(case["scenario_ids"]) <= outcomes.keys() or any(v != "PASSED" for v in outcomes.values()):
            return False, evidence
        if gate := case.get("behavior_gate"):
            command = cfg.get("behavior_gates", {}).get(gate)
            if not command:
                raise ValueError(f"missing operator-configured behavior gate {gate}")
            status, out = run_cmd(command.replace("{ws}", shlex.quote(work)))
            evidence["behavior_gate"] = {"name": gate, "exit": status, "output": out}
            if status not in (0, 1):
                raise RuntimeError(f"behavior gate infrastructure failure ({status}): {out[-500:]}")
            if status:
                return False, evidence
        return True, evidence


def preflight(case, cfg):
    validate(case)
    for files in case["references"]:
        if not grade(files, case, cfg)[0]:
            raise ValueError(f"{case['id']}: a correct alternative failed")
    for files in case["mutants"]:
        passed, evidence = grade(files, case, cfg)
        outcomes = evidence.get("test", {}).get("outcomes", {})
        runtime_rejected = evidence.get("behavior_gate", {}).get("exit") == 1
        scenario_rejected = any(outcomes.get(name) == "FAILED" for name in case["scenario_ids"])
        if passed or not (runtime_rejected or scenario_rejected):
            raise ValueError(f"{case['id']}: mutant was not rejected by an independent behavioral assertion")
    for name, level in case["levels"].items():
        if not grade({**level["start"], **level["reference"]}, case, cfg)[0]:
            raise ValueError(f"{case['id']}/{name}: reference failed")


def first_failed_stage(status, evidence):
    if status == "pass":
        return None
    if status == "infrastructure_error":
        return "infrastructure"
    if "behavior_gate" in evidence:
        return "behavior_gate"
    if "test" in evidence:
        return "test"
    if "check" in evidence:
        return "check"
    return "answer"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--levels", nargs="+", choices=LEVELS, default=list(LEVELS))
    args = parser.parse_args()
    if not args.preflight and not args.out:
        parser.error("--out required for live evaluation")
    suite = load_json(args.suite)
    if suite["visibility"] == "blind" and args.suite.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("keep blind release suites outside the corpus checkout")
    cases = suite["cases"]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        parser.error("release suite must contain distinct cases")
    cfg = expand_cfg_paths(load_json(args.config))
    for case in cases:
        if suite["visibility"] == "blind" and case["family"] in {"event", "recorded-events", "rest-errors", "authorization", "permissions-roles", "rest"}:
            if not case.get("behavior_gate"):
                parser.error(f"{case['id']}: this release family requires an independent behavior gate")
        preflight(case, cfg)
    if args.preflight:
        print(f"{len(cases)} cases passed reference, level and mutation checks")
        return
    context = (Path(__file__).parent / "contexts/short.md").read_text().strip()
    metadata = {"suite_sha256": hashlib.sha256(args.suite.read_bytes()).hexdigest(),
                "suite_id": suite["id"], "visibility": suite["visibility"], "model": cfg["model"],
                "levels": args.levels, "temperature": cfg.get("temperature", 0.2),
                "max_tokens": cfg.get("max_tokens", 4096), "context_sha256": hashlib.sha256(context.encode()).hexdigest(),
                "grader_sha256": hashlib.sha256(json.dumps(
                    [cfg["daemon"], cfg.get("behavior_gates", {})], sort_keys=True).encode()).hexdigest()}
    with args.out.open("x") as output:
        output.write(json.dumps({"protocol": metadata}) + "\n")
        counts = Counter()
        for case in cases:
            for name in args.levels:
                level = case["levels"][name]
                prompt = (level["prompt"] + "\nEditable files: " + json.dumps(level["editable"])
                          + "\nStarting files: " + json.dumps(level["start"])
                          + '\nReturn only JSON of the form {"files":{"path":"source"}}.')
                raw, evidence = "", {}
                try:
                    raw = live_answer(cfg, context, prompt)
                    answer, error = parse_answer(raw)
                    files = answer.get("files") if isinstance(answer, dict) else None
                    if error or not isinstance(files, dict) or not files or files.keys() - set(level["editable"]) or not all(isinstance(s, str) for s in files.values()):
                        status, evidence = "fail", {"reason": "invalid patch or out-of-scope paths"}
                    else:
                        ok, evidence = grade({**level["start"], **files}, case, cfg)
                        status = "pass" if ok else "fail"
                except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
                    status, evidence = "infrastructure_error", {"error": str(exc)}
                counts[name, status] += 1
                output.write(json.dumps({"id": case["id"], "family": case["family"], "level": name,
                                         "status": status, "first_failed_stage": first_failed_stage(status, evidence),
                                         "raw_answer": raw, "evidence": evidence}) + "\n")
                output.flush()
        output.write(json.dumps({"summary": {name: {status: counts[name, status] for status in ("pass", "fail", "infrastructure_error")}
                                              for name in args.levels}}) + "\n")
    if any(status == "infrastructure_error" for _, status in counts):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
