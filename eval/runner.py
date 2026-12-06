#!/usr/bin/env python3
"""Acceptance eval runner for vernac-corpus.

Grades model answers against the real Vernac 1.0.0 daemon (ScenarioCli
check/test inside docker). Two answer sources:

  --mock   answer from the frozen reference solution (pipeline smoke test)
  live     answer from an OpenAI-compatible /chat/completions endpoint
           configured in the model config JSON

Host paths in the config are expressed through the VC_HOME environment
variable (expanded with os.path.expandvars; daemon commands run through
the shell, which expands it too). Live requests are retried with backoff
on transport errors, HTTP errors and empty contents; a request that
ultimately fails is recorded as a per-ticket failure instead of aborting
the whole run.

Usage:
  python runner.py --eval-dir /path/to/eval \
      --config /path/to/eval/model-configs/qwen4-base-full.json \
      --out /tmp/results.jsonl [--mock] [--limit 6] [--only ev-acc-001]

The runner needs python3 plus a working docker CLI (daemon commands are
executed through it). See eval/README.md for the container invocation
used on the build host.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time
import urllib.error, urllib.request

def load_json(p):
    with open(p) as f:
        return json.load(f)

def run_cmd(cmd, timeout=240):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")

def materialize(ws, files):
    for rel, content in (files or {}).items():
        dest = os.path.join(ws, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w") as f:
            f.write(content)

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

def live_answer(cfg, context, ticket_text):
    body = {
        "model": cfg["model"],
        "temperature": cfg.get("temperature", 0.2),
        "max_tokens": cfg.get("max_tokens", 4096),
        "messages": [
            {"role": "system", "content": context},
            {"role": "user", "content": ticket_text},
        ],
    }
    key = load_api_key(cfg)
    if not key:
        raise RuntimeError("no API key configured (api_key_env / api_key_file)")
    attempts = int(cfg.get("retries", 5)) + 1
    backoff = int(cfg.get("retry_backoff_s", 20))
    last_err = RuntimeError("no attempt made")
    for attempt in range(attempts):
        req = urllib.request.Request(
            cfg["base_url"].rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(req, timeout=cfg.get("request_timeout_s", 600)) as r:
                data = json.loads(r.read())
            content = data["choices"][0]["message"].get("content")
            if content:
                return content
            last_err = RuntimeError("empty message content in completion")
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read()[:300].decode("utf-8", "replace")
            except Exception:
                pass
            last_err = RuntimeError("HTTP %s: %s" % (e.code, detail))
        except Exception as e:
            last_err = e
        if attempt < attempts - 1:
            wait = backoff * (attempt + 1)
            print("live_answer retry %d/%d after error: %s (sleeping %ss)"
                  % (attempt + 1, attempts - 1, last_err, wait), flush=True)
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

def grade_ticket(t, answer, cfg, eval_dir):
    det = {"id": t["id"], "kind": t["kind"], "skill": t["skill"]}
    if not isinstance(answer, dict):
        det.update({"grade": "fail", "reason": "unparseable answer"})
        return False, det
    root = cfg.get("workspace_root") or tempfile.gettempdir()
    os.makedirs(root, exist_ok=True)
    ws = tempfile.mkdtemp(prefix="ev-ws-", dir=root)
    try:
        materialize(ws, t["start"]["files"])
        if t["kind"] in ("implementation", "repair"):
            if not isinstance(answer.get("files"), dict) or not answer["files"]:
                det.update({"grade": "fail", "reason": "answer has no files map"})
                return False, det
            materialize(ws, answer["files"])
            rc_check, out_check = run_cmd(cfg["daemon"]["check"].format(ws=ws))
            det["check_exit"] = rc_check
            if rc_check != 0:
                det.update({"grade": "fail", "reason": "daemon check failed",
                            "check_tail": out_check[-1500:]})
                return False, det
            rc_test, out_test = run_cmd(cfg["daemon"]["test"].format(ws=ws))
            det["test_exit"] = rc_test
            seen = sorted(set(m[0] for m in re.findall(r"(\w+)\"?\s*[:=]?\s*\"?(PASSED|FAILED)", out_test)))
            det["scenarios_seen"] = seen
            if rc_test != 0:
                det.update({"grade": "fail", "reason": "daemon test failed",
                            "test_tail": out_test[-1500:]})
                return False, det
            missing = [s for s in t["expected"]["scenario_ids"] if s not in out_test]
            if missing:
                det.update({"grade": "fail", "reason": "expected scenario ids missing from test output",
                            "missing": missing, "test_tail": out_test[-1500:]})
                return False, det
            det["grade"] = "pass"
            return True, det
        else:
            given = answer.get("verdict")
            det["verdict_given"] = given
            det["verdict_expected"] = t["expected"]["verdict"]
            ok = given == t["expected"]["verdict"]
            det["grade"] = "pass" if ok else "fail"
            return ok, det
    finally:
        shutil.rmtree(ws, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()

    cfg = load_json(args.config)
    for k in ("api_key_file", "workspace_root"):
        if cfg.get(k):
            cfg[k] = os.path.expandvars(cfg[k])
    ev = args.eval_dir
    ctx = open(os.path.join(ev, cfg["context"])).read()
    tickets_dir = os.path.join(ev, "tickets")
    ref_root = os.path.join(tickets_dir, "references")

    all_ids = sorted(i[:-5] for i in os.listdir(tickets_dir)
                     if i.endswith(".json") and i.startswith("ev-acc-"))
    ids = [i for i in all_ids if not args.only or i in set(args.only)]
    if args.limit:
        ids = ids[:args.limit]

    results = []
    def record(det):
        det["config"] = cfg["name"]
        results.append(det)
        with open(args.out, "a") as f:
            f.write(json.dumps(det) + "\n")
        print(det.get("id"), det.get("grade"), det.get("reason", ""), flush=True)

    for tid in ids:
        t = load_json(os.path.join(tickets_dir, tid + ".json"))
        t0 = time.time()
        if args.mock:
            if t["kind"] == "verification":
                answer = {"verdict": t["expected"]["verdict"]}
            else:
                answer = {"files": reference_files(os.path.join(ref_root, tid))}
        else:
            try:
                raw = live_answer(cfg, ctx, t["ticket"])
            except Exception as e:
                record({"id": tid, "kind": t["kind"], "skill": t["skill"],
                        "grade": "fail", "reason": "live error: %s" % e})
                continue
            answer, err = parse_answer(raw)
            if answer is None:
                record({"id": tid, "kind": t["kind"], "skill": t["skill"],
                        "grade": "fail",
                        "reason": "parse error: " + (err or "")})
                continue
        ok, det = grade_ticket(t, answer, cfg, ev)
        det["seconds"] = round(time.time() - t0, 1)
        record(det)

    n = len(results)
    p = sum(1 for r in results if r["grade"] == "pass")
    summary = {"config": cfg["name"], "tickets": n, "passed": p, "failed": n - p}
    with open(args.out, "a") as f:
        f.write(json.dumps({"summary": summary}) + "\n")
    print(json.dumps(summary), flush=True)

if __name__ == "__main__":
    main()
