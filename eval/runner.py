#!/usr/bin/env python3
"""Acceptance eval runner for vernac-corpus.

Grades model answers against the real Vernac 1.0.0 daemon (ScenarioCli
check/test inside docker). Two answer sources:

  --mock   answer from the frozen reference solution (pipeline smoke test)
  live     answer from an OpenAI-compatible /chat/completions endpoint
           configured in the model config JSON

Usage:
  python runner.py --eval-dir /path/to/eval \
      --config /path/to/eval/model-configs/qwen4-base-full.json \
      --out /tmp/results.jsonl [--mock] [--limit 6] [--only ev-acc-001 ev-acc-046]

The runner needs python3 plus a working docker CLI (daemon commands are
executed through it). Host paths in the config are expressed through the
VC_HOME environment variable ($VC_HOME); nothing server-specific is
stored in the repo. See eval/README.md for the container invocation
used on the build host.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
import urllib.error, urllib.request
from pathlib import Path
from contextlib import ExitStack
from grounded import observations, prompt_with_evidence, score as score_grounded
from warm_daemon import WarmDaemon
from feedback import diagnostic_entries, recovery_feedback
import shlex

def load_json(p):
    with open(p) as f:
        return json.load(f)

def expand_cfg_paths(cfg):
    for k in ("api_key_file", "workspace_root"):
        if cfg.get(k):
            cfg[k] = os.path.expandvars(cfg[k])
    return cfg

def run_cmd(cmd, timeout=240):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")

def materialize(ws, files):
    for rel, content in (files or {}).items():
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts or not isinstance(content, str):
            raise ValueError(f"invalid workspace file: {rel!r}")
        dest = os.path.join(ws, rel)
        target = Path(dest)
        if target.is_file() and target.read_bytes() == content.encode("utf-8"):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

def reference_files(refdir):
    files = {}
    for root, _, names in os.walk(refdir):
        for n in names:
            full = os.path.join(root, n)
            rel = os.path.relpath(full, refdir)
            with open(full) as f:
                files[rel] = f.read()
    return files

def load_api_key(cfg):
    key = os.environ.get(cfg.get("api_key_env", "OPENAI_API_KEY"), "")
    f = cfg.get("api_key_file")
    if f and not key:
        want = cfg.get("api_key_var", "OPENROUTER_API_KEY")
        try:
            for line in open(f):
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    if k == want:
                        return v
        except OSError:
            pass
    return key


def ticket_prompt(ticket, include_workspace=True):
    prompt = ticket["ticket"]
    files = ticket["start"]["files"]
    if include_workspace:
        for path, body in sorted(files.items()):
            # Staged tickets may already contain the complete file contents.
            if body and body.strip() not in prompt:
                prompt += f"\n\nFile: {path}\n```vernac\n{body.rstrip()}\n```"
    return prompt

def verdict_config(cfg):
    """Use a bounded completion budget for both independent verdict arms."""
    return {**cfg, "max_tokens": cfg.get("verdict_max_tokens", 384)}


def live_answer(cfg, context, ticket_text, followup=(), capture=None):
    body = {
        "model": cfg["model"],
        "temperature": cfg.get("temperature", 0.2),
        "max_tokens": cfg.get("max_tokens", 4096),
        "messages": [
            {"role": "system", "content": context},
            {"role": "user", "content": ticket_text},
            *followup,
        ],
    }
    key = load_api_key(cfg)
    if not key:
        raise RuntimeError("no API key found (set the api_key_env variable or an api_key_file outside the repo)")
    attempts = int(cfg.get("retries", 5)) + 1
    last_err = None
    for attempt in range(attempts):
        req = urllib.request.Request(
            cfg["base_url"].rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json",
                     "User-Agent": "vc-eval/1.0",
                     "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("request_timeout_s", 600)) as r:
                data = json.loads(r.read())
            choice = (data.get("choices") or [{}])[0]
            content = choice.get("message", {}).get("content")
            finish_reason = choice.get("finish_reason")
            if capture is not None:
                capture.update(finish_reason=finish_reason, usage=data.get("usage"), request_attempts=attempt + 1)
            if content is None and finish_reason == "length":
                # A spent token budget is a model outcome, even when no visible text was emitted.
                return ""
            if content is None:
                last_err = RuntimeError("endpoint returned empty content (choices[0].message.content is null)")
            else:
                return content
        except urllib.error.HTTPError as e:
            try:
                detail = (e.read() or b"")[:300].decode("utf-8", "replace")
            except Exception:
                detail = ""
            last_err = RuntimeError("HTTP %s: %s" % (e.code, detail.strip()))
        except Exception as e:
            last_err = e
        if attempt < attempts - 1:
            wait = int(cfg.get("retry_backoff_s", 20)) * (attempt + 1)
            print("live_answer: error on attempt %d/%d: %s; sleeping %ss" %
                  (attempt + 1, attempts, last_err, wait), flush=True)
            time.sleep(wait)
    raise last_err

def parse_answer(text):
    text = text.strip()
    fence = "```"
    if text.startswith(fence):
        text = re.sub(r"^```[a-z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    try:
        return json.loads(text), None
    except Exception:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0)), None
            except Exception as e:
                return None, "json parse: %s" % e
        return None, "no JSON object in answer"

def grade_ticket(t, answer, cfg, eval_dir, evidence=None, warm=None, workspace=None):
    if evidence is None:
        evidence = {}
    det = {"id": t["id"], "kind": t["kind"], "skill": t["skill"]}
    if not isinstance(answer, dict):
        det.update({"grade": "fail", "reason": "unparseable answer"})
        return False, det
    root = cfg.get("workspace_root") or tempfile.gettempdir()
    os.makedirs(root, exist_ok=True)
    ws = workspace or tempfile.mkdtemp(prefix="ev-ws-", dir=root)
    try:
        if workspace is None:
            materialize(ws, t["start"]["files"])
        if t["kind"] in ("implementation", "repair"):
            if not isinstance(answer.get("files"), dict) or not answer["files"]:
                det.update({"grade": "fail", "reason": "answer has no files map"})
                return False, det
            required_paths = set(re.findall(r"^- (src/[^\s]+\.vernac)$", t["ticket"], re.M))
            paths = answer["files"].keys()
            if any(not isinstance(path, str) or not path.endswith(".vernac")
                   or not path.startswith(("src/main/vernac/", "src/test/vernac/"))
                   or ".." in Path(path).parts for path in paths):
                det.update(grade="fail", reason="answer contains an invalid Vernac workspace path")
                return False, det
            if required_paths and paths - required_paths - t["start"]["files"].keys():
                det.update(grade="fail", reason="answer contains a path outside the ticket contract")
                return False, det
            materialize(ws, answer["files"])
            rc_check, out_check = warm.check() if warm else run_cmd(cfg["daemon"]["check"].replace("{ws}", shlex.quote(ws)))
            evidence["check_output"] = out_check
            det["check_exit"] = rc_check
            if rc_check != 0:
                det.update({"grade": "fail", "reason": "daemon check failed",
                            "check_tail": out_check[-1500:]})
                return False, det
            rc_test, out_test = warm.test() if warm else run_cmd(cfg["daemon"]["test"].replace("{ws}", shlex.quote(ws)))
            evidence["test_output"] = out_test
            det["test_exit"] = rc_test
            outcomes = diagnostic_entries(out_test).get("outcomes", {})
            passed = {name.rsplit(".", 1)[-1] for name, result in outcomes.items() if result == "PASSED"}
            det["scenarios_seen"] = sorted(passed)
            if rc_test != 0 or not outcomes or any(result != "PASSED" for result in outcomes.values()):
                det.update({"grade": "fail", "reason": "daemon test failed",
                            "test_tail": out_test[-1500:]})
                return False, det
            missing = sorted(set(t["expected"]["scenario_ids"]) - passed)
            if missing:
                det.update({"grade": "fail", "reason": "expected scenario ids missing from test output",
                            "missing": missing, "test_tail": out_test[-1500:]})
                return False, det
            det["grade"] = "pass"
            return True, det
        else:
            if cfg.get("capture_verification_evidence"):
                rc_check, check = run_cmd(cfg["daemon"]["check"].replace("{ws}", shlex.quote(ws)))
                evidence["check_output"] = check
                rc_test, test = (None, "")
                if rc_check == 0:
                    rc_test, test = run_cmd(cfg["daemon"]["test"].replace("{ws}", shlex.quote(ws)))
                    evidence["test_output"] = test
                det["observed_daemon_verdict"] = "valid" if rc_check == rc_test == 0 else "invalid"
                det["root_cause"] = answer.get("root_cause")
            given = answer.get("verdict")
            det["verdict_given"] = given
            det["verdict_expected"] = t["expected"]["verdict"]
            ok = given == t["expected"]["verdict"]
            det["grade"] = "pass" if ok else "fail"
            return ok, det
    finally:
        if workspace is None:
            shutil.rmtree(ws, ignore_errors=True)



def evaluate_grounded(ticket, cfg, context):
    root = cfg.get("workspace_root")
    if root:
        os.makedirs(root, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ev-evidence-", dir=root) as work:
        materialize(work, ticket["start"]["files"])
        check_exit, check = run_cmd(cfg["daemon"]["check"].replace("{ws}", shlex.quote(work)))
        test_exit, test = None, ""
        if check_exit == 0:
            test_exit, test = run_cmd(cfg["daemon"]["test"].replace("{ws}", shlex.quote(work)))
        observed = observations(check_exit, check, test_exit, test)
    prompt = prompt_with_evidence(ticket_prompt(ticket), observed)
    generation = {}
    raw = live_answer(verdict_config(cfg), context, prompt, capture=generation)
    answer, error = parse_answer(raw)
    save_raw(ticket["id"], "", {"grounded_verification": {
        "prompt": prompt, "raw_answer": raw, "answer": answer, "parse_error": error,
        "check_output": check, "test_output": test, "observed": observed, "generation": generation,
    }})
    return {**score_grounded(answer, observed), "finish_reason": generation.get("finish_reason")}

def evaluate_answer(ticket, raw, cfg, eval_dir, context, repair_turns):
    with ExitStack() as stack:
        workspace, warm = None, None
        if cfg.get("warm") and ticket["kind"] in {"implementation", "repair"}:
            root = cfg.get("workspace_root")
            if root:
                os.makedirs(root, exist_ok=True)
            workspace = stack.enter_context(tempfile.TemporaryDirectory(prefix="ev-ws-", dir=root))
            materialize(workspace, ticket["start"]["files"])
            warm = stack.enter_context(WarmDaemon(cfg["daemon"]["mcp_argv"], workspace))
        return evaluate_attempts(ticket, raw, cfg, eval_dir, context, repair_turns, warm, workspace)


def evaluate_attempts(ticket, raw, cfg, eval_dir, context, repair_turns, warm, workspace):
    history, candidate, attempts = [], {}, []
    for turn in range(repair_turns + 1):
        answer, error = parse_answer(raw)
        output = {}
        previous_candidate = candidate
        unchanged = False
        if error:
            report = {"id": ticket["id"], "kind": ticket["kind"], "skill": ticket["skill"],
                      "grade": "fail", "reason": "parse error: " + error}
        else:
            if ticket["kind"] in {"implementation", "repair"} and isinstance(answer, dict):
                patch = answer.get("files")
                if isinstance(patch, dict) and patch:
                    candidate = {**candidate, **patch}
                    answer = {"files": candidate}
                    unchanged = turn > 0 and candidate == previous_candidate
            _, report = grade_ticket(ticket, answer, cfg, eval_dir, output, warm, workspace)
        attempts.append({"raw_answer": raw, "answer": answer, **output, "report": report.copy(),
                         "unchanged_candidate": unchanged})
        save_raw(ticket["id"], raw if turn == 0 else "", {
            "answer": answer, "attempts": attempts,
            "check_output": output.get("check_output"), "test_output": output.get("test_output"),
        })
        if report["grade"] == "pass" or ticket["kind"] == "verification" or turn == repair_turns:
            break
        if report["reason"] in {"answer contains an invalid Vernac workspace path",
                                "answer contains a path outside the ticket contract"}:
            candidate = previous_candidate
        history.extend([
            {"role": "assistant", "content": raw},
            {"role": "user", "content": recovery_feedback(
                report, output.get("check_output", ""), output.get("test_output", ""))},
        ])
        try:
            raw = live_answer(cfg, context, ticket_prompt(ticket, not cfg.get("legacy_prompt")), history)
        except Exception as exc:
            report["infrastructure_error"] = True
            report["recovery_error"] = str(exc)
            break
    report["first_grade"] = attempts[0]["report"]["grade"]
    report["attempt_count"] = len(attempts)
    report["unchanged_repair_attempts"] = sum(attempt["unchanged_candidate"] for attempt in attempts)
    return report

RAW_DIR = None

def save_raw(tid, raw, extra=None):
    """Persist raw model answers and full daemon outputs per ticket.

    Writes <out-dir>/raw/<config>/<ticket>.json (merged) and .raw.txt."""
    if not RAW_DIR:
        return
    try:
        os.makedirs(RAW_DIR, exist_ok=True)
        p = os.path.join(RAW_DIR, tid + ".json")
        d = {"id": tid}
        if os.path.isfile(p):
            try:
                with open(p) as f:
                    d = json.load(f)
            except Exception:
                d = {"id": tid}
        if raw:
            d["raw_answer"] = raw
        if extra:
            d.update(extra)
        with open(p, "w") as f:
            json.dump(d, f)
        if raw:
            with open(os.path.join(RAW_DIR, tid + ".raw.txt"), "w") as f:
                f.write(raw)
    except Exception as e:
        print("save_raw failed:", tid, e, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--repair-turns", type=int, choices=range(3), default=0)
    ap.add_argument("--warm", action="store_true", help="Use one ScenarioCli MCP session per implementation/repair ticket")
    ap.add_argument("--legacy-prompt", action="store_true", help="Send exactly the staged ticket text")
    ap.add_argument("--verification-evidence", action="store_true", help="Record independent daemon outputs for verification")
    ap.add_argument("--grounded-verification", action="store_true", help="Add an independent verification turn with daemon evidence")
    ap.add_argument("--verdict-max-tokens", type=int, help="Override the separate verdict completion budget (default 384)")
    args = ap.parse_args()
    if args.mock and args.grounded_verification:
        ap.error("--grounded-verification requires a live endpoint")
    if args.mock and args.repair_turns:
        ap.error("--repair-turns requires a live endpoint")

    cfg = expand_cfg_paths(load_json(args.config))
    if args.verdict_max_tokens is not None:
        cfg["verdict_max_tokens"] = args.verdict_max_tokens
    verdict_budget = verdict_config(cfg)["max_tokens"]
    if type(verdict_budget) is not int or verdict_budget <= 0:
        ap.error("verdict_max_tokens must be a positive integer")
    if args.warm and (args.mock or not cfg.get("daemon", {}).get("mcp_argv")):
        ap.error("--warm requires live scoring and daemon.mcp_argv in the config")
    cfg["warm"] = args.warm
    if args.warm:
        cfg["name"] += "-warm"
    cfg["legacy_prompt"] = args.legacy_prompt
    cfg["capture_verification_evidence"] = args.verification_evidence
    if args.repair_turns:
        cfg["name"] += f"-repair{args.repair_turns}"
    if Path(args.out).exists():
        ap.error("results path already exists; choose a fresh path")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    ev = args.eval_dir
    ctx = open(os.path.join(ev, cfg["context"])).read()
    if not args.legacy_prompt:
        ctx = ctx.strip()
    tickets_dir = os.path.join(ev, "tickets")
    ref_root = os.path.join(tickets_dir, "references")

    all_ids = sorted(i[:-5] for i in os.listdir(tickets_dir)
                     if i.endswith(".json") and i.startswith("ev-acc-"))
    ids = [i for i in all_ids if not args.only or i in set(args.only)]
    if args.only and set(args.only) - set(all_ids):
        ap.error("unknown --only ticket ID")
    if args.limit is not None:
        if args.limit < 1:
            ap.error("--limit must be positive")
        ids = ids[:args.limit]

    metadata = {
        "model": cfg["model"], "mock": args.mock,
        "context": cfg["context"], "context_sha256": hashlib.sha256(ctx.encode()).hexdigest(),
        "temperature": cfg.get("temperature", 0.2), "max_tokens": cfg.get("max_tokens", 4096),
        "warm": args.warm, "repair_turns": args.repair_turns, "legacy_prompt": args.legacy_prompt,
        "verdict_max_tokens": verdict_budget,
        "verification_evidence": args.verification_evidence, "grounded_verification": args.grounded_verification,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "daemon_commands_sha256": hashlib.sha256(json.dumps(cfg.get("daemon"), sort_keys=True).encode()).hexdigest(),
        "tickets": {tid: hashlib.sha256((Path(tickets_dir) / f"{tid}.json").read_bytes()).hexdigest()
                    for tid in ids},
    }
    with Path(args.out + ".protocol.json").open("x") as protocol_file:
        json.dump(metadata, protocol_file, indent=2)
        protocol_file.write("\n")

    global RAW_DIR
    RAW_DIR = os.path.join(os.path.dirname(os.path.abspath(args.out)) or ".", "raw", cfg["name"])
    results = []
    def record(det):
        results.append(det)
        with open(args.out, "a") as f:
            f.write(json.dumps(det) + "\n")
        print(det["id"], det.get("grade"), det.get("reason", ""), flush=True)

    for tid in ids:
        t = load_json(os.path.join(tickets_dir, tid + ".json"))
        t0 = time.time()
        try:
            if args.mock:
                if t["kind"] == "verification":
                    answer = {"verdict": t["expected"]["verdict"]}
                else:
                    answer = {"files": reference_files(os.path.join(ref_root, tid))}
                output = {}
                _, det = grade_ticket(t, answer, cfg, ev, output)
                save_raw(tid, "", {"answer": answer, **output})
            else:
                prompt = ticket_prompt(t, not args.legacy_prompt)
                save_raw(tid, "", {"prompt": prompt, "system_context": ctx})
                is_verdict = t["kind"] == "verification"
                generation = {}
                raw = live_answer(verdict_config(cfg) if is_verdict else cfg, ctx, prompt, capture=generation)
                save_raw(tid, "", {"generation": generation})
                det = evaluate_answer(t, raw, cfg, ev, ctx, args.repair_turns)
                if generation.get("finish_reason") == "length":
                    det["first_answer_truncated"] = True
                if args.grounded_verification and t["kind"] == "verification":
                    try:
                        det["grounded_verification"] = evaluate_grounded(t, cfg, ctx)
                    except Exception as exc:
                        det["grounded_verification_error"] = str(exc)
        except Exception as e:
            det = {"config": cfg["name"], "id": tid, "kind": t["kind"],
                   "skill": t["skill"], "grade": "fail",
                   "reason": "live error: %s" % e, "infrastructure_error": True}
        det["config"] = cfg["name"]
        det["seconds"] = round(time.time() - t0, 1)
        record(det)

    n = len(results)
    p = sum(1 for r in results if r["grade"] == "pass")
    summary = {"config": cfg["name"], "tickets": n, "passed": p, "failed": n - p, "repair_turns": args.repair_turns,
               "first_passed": sum(r.get("first_grade", r["grade"]) == "pass" for r in results),
               "unchanged_repair_attempts": sum(r.get("unchanged_repair_attempts", 0) for r in results),
               "truncated_blind_verdicts": sum(r.get("first_answer_truncated", False) for r in results if r["kind"] == "verification"),
               "truncated_grounded_verdicts": sum(r.get("grounded_verification", {}).get("finish_reason") == "length"
                                                 for r in results),
               "infrastructure_errors": sum(r.get("infrastructure_error", False) for r in results)}
    with open(args.out, "a") as f:
        f.write(json.dumps({"summary": summary}) + "\n")
    print(json.dumps(summary))

if __name__ == "__main__":
    main()
