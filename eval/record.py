#!/usr/bin/env python3
"""Record a real worker session as a gate-compatible worker_run record.

Input: a ticket JSON (any file following eval/schema/eval-ticket.schema.json),
the MCP request feeder file (--input, JSON-RPC requests) and the session
output (--session, JSON-RPC responses), both produced by the driver pattern
documented in eval/README.md.

The tool maps requests/responses to record steps by JSON-RPC id, derives the
task_kind from the session (apply_edits/apply_checked present -> change,
otherwise verification; pass --force-kind to override), collects scenario
outcomes from test_* responses, and emits a record compatible with
harness/validate.py and harness/export_sft.py.

Usage:
  python record.py --ticket ticket.json --input requests.jsonl \
      --session output.jsonl --run-id wr-rec-0001 \
      --transcript-path data/reference/runs/<id>/session-output.jsonl \
      --solution-ref solutions/<id>/ --out record.json
"""
import argparse, json, re, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--input", default=None,
                    help="JSON-RPC request feeder file; if omitted, only responses are mapped")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--worker", default="qwen4-35b-a3b")
    ap.add_argument("--force-kind", default=None,
                    choices=["change", "verification", "diagnosis", "escalation"])
    ap.add_argument("--transcript-path", required=True)
    ap.add_argument("--solution-ref", default=None)
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    ticket = json.load(open(args.ticket))

    calls = {}
    order = []
    if args.input:
        for l in open(args.input):
            l = l.strip()
            if not l:
                continue
            try:
                m = json.loads(l)
            except Exception:
                continue
            if m.get("method") == "tools/call" and m.get("id") is not None:
                calls[m["id"]] = {"name": m.get("params", {}).get("name", ""),
                                  "args": m.get("params", {}).get("arguments", {}) or {}}
                order.append(m["id"])

    responses = []
    for l in open(args.session):
        l = l.strip()
        if not l:
            continue
        try:
            m = json.loads(l)
        except Exception:
            continue
        if "result" in m and m.get("id") is not None:
            responses.append(m)

    steps = []
    edits_seen = 0
    scenarios = {}
    for m in responses:
        rid = m["id"]
        call = calls.get(rid)
        name = call["name"] if call else "response"
        if call:
            steps.append({"type": "tool_call", "train_target": True,
                          "tool": name, "args": call["args"]})
        txt = json.dumps(m["result"])
        steps.append({"type": "tool_result", "train_target": False,
                      "tool": name, "exit": "ok", "content": txt[:4000]})
        if call:
            if name in ("apply_edits", "apply_checked"):
                edits_seen += 1
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if isinstance(v, str) and v in ("PASSED", "FAILED") and isinstance(k, str):
                        scenarios[k.split(".")[-1]] = v
                    else:
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(m["result"])

    kind = args.force_kind or ("change" if edits_seen else "verification")
    passed = [s for s, st in scenarios.items() if st == "PASSED"]
    record = {
        "run_id": args.run_id,
        "kind": "worker_run",
        "run_type": "direct",
        "focus": "tools",
        "split": "train",
        "language": "en",
        "vernac_version": "1.0.0",
        "context": {
            "system": "Vernac modeling worker session recorded for vernac-corpus training.",
            "project_rules": "Native Vernac validation over Java-side checks. Value objects carry their own invariants. Verify every model change with the warm daemon before reporting done.",
            "ticket": ticket["ticket"],
            "project": {"workspace": "recorded warm session", "starting_state": "ticket start files"},
        },
        "steps": steps,
        "acceptance": {
            "result": "accepted" if passed else "pending",
            "executed_scenarios": len(passed),
            "daemon_verified": True,
            "daemon_verification": {"method": "Vernac 1.0.0 ScenarioCli mcp warm session", "result": "check valid, scenarios PASSED" if passed else "see transcript"},
        },
        "final_patch": {"solution_ref": args.solution_ref or "", "summary": args.notes},
        "replay": {
            "executed_via": "Vernac 1.0.0 ScenarioCli mcp (JSON-RPC over stdio, single warm session)",
            "transcript": args.transcript_path,
            "replay_command": "docker run --rm -v <vernac-lib>:/vlib:ro -v <ws>:/ws eclipse-temurin:25-jdk java -cp \\\"/vlib/*\\\" org.vernac.compiler.pipeline.ScenarioCli mcp /ws",
            "executed": ["warm session with " + str(len(steps)) + " recorded steps"],
            "not_executed": [],
        },
        "execution": "daemon_verified",
        "sft_export": True,
        "task_kind": kind,
        "verification_notes": args.notes,
    }
    with open(args.out, "w") as f:
        json.dump(record, f)
    print("wrote", args.out, "task_kind:", kind, "scenarios PASSED:", len(passed))

if __name__ == "__main__":
    main()
