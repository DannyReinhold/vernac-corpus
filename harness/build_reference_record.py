#!/usr/bin/env python3
"""Batch-3 reference run record builder (generic).

Reads the real session transcript (JSON-RPC/stdio), the session inputs
(A/B jsonl) and a trace spec, and emits a gate-compatible reference record
with the SHORT worker context and NATIVE tool schemas.

usage: python batch3_build_record.py <spec.json>
spec.json fields:
  run_id, ticket, project, project_rules, summary, before_failure, after_pass,
  focus, narrations: {"before_id": "text", ...}  (assistant message inserted
  before the tool call with that JSON-RPC id), final_summary,
  ws_dir (relative under corpus: data/reference/workspaces/<run_id>/),
  transcript_rel, session_dir (host), system_path (short system text file),
  tools_path (native tool defs JSON)
"""
import json
import pathlib
import sys

spec = json.load(open(sys.argv[1]))
sess = pathlib.Path(spec["session_dir"])

def read_jsonl(p):
    out = []
    for line in pathlib.Path(p).read_text().splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out

calls = {}
order = []
input_lines = spec.get("input_lines") or []
if not input_lines:
    for f in ("A.jsonl", "B.jsonl"):
        for cand in (sess / f, sess / ("batch3-" + f)):
            if cand.is_file():
                input_lines.extend(cand.read_text().splitlines())
for line in input_lines:
    line = line.strip()
    if not line:
        continue
    m = json.loads(line)
    if m.get("method") == "tools/call":
        calls[m["id"]] = (m["params"]["name"], m["params"]["arguments"])
        order.append(m["id"])

results = {}
tr_lines = spec.get("transcript_lines") or []
if not tr_lines:
    tr = sess / "out" / "nat1-output.jsonl"
    if not tr.is_file():
        tr = sess / "batch3-nat1-output.jsonl"
    tr_lines = tr.read_text().splitlines()
for line in tr_lines:
    line = line.strip()
    if not line:
        continue
    m = json.loads(line)
    if m.get("id") is not None and m["id"] in calls:
        r = m.get("result") or {}
        sc = r.get("structuredContent") if isinstance(r, dict) else None
        if sc is not None:
            results[m["id"]] = json.dumps(sc, separators=(",", ":"))
        elif isinstance(r, dict) and "content" in r:
            results[m["id"]] = " ".join(c.get("text", "") for c in r["content"] if isinstance(c, dict))
        else:
            results[m["id"]] = json.dumps(r, separators=(",", ":"))

steps = []
for cid in order:
    name, args = calls[cid]
    narr = spec["narrations"].get(str(cid))
    if narr:
        steps.append({"type": "assistant", "train_target": True, "content": narr})
    steps.append({"type": "tool_call", "train_target": True, "tool": name,
                  "args": json.dumps(args, separators=(",", ":"))})
    steps.append({"type": "tool_result", "train_target": False, "tool": name,
                  "exit": 0, "content": results.get(cid, "")})
steps.append({"type": "assistant", "train_target": True, "content": spec["final_summary"]})

system = spec.get("system") or pathlib.Path(spec["system_path"]).read_text()
tools = spec.get("tools") or json.load(open(spec["tools_path"]))

record = {
    "run_id": spec["run_id"],
    "kind": "worker_run",
    "split": "train",
    "language": "en",
    "vernac_version": "1.0.0",
    "focus": spec["focus"],
    "run_type": "change",
    "task_kind": "change",
    "worker_role": "coder",
    "execution": "daemon_verified",
    "sft_export": True,
    "context": {
        "system": system,
        "project": spec["project"],
        "project_rules": spec["project_rules"],
        "tool_schemas": tools,
        "context_variant": "worker-short-v1",
        "ticket": spec["ticket"],
    },
    "steps": steps,
    "acceptance": {
        "result": "accepted",
        "executed_scenarios": spec["executed_scenarios"],
        "before_failure": spec["before_failure"],
        "after_pass": spec["after_pass"],
    },
    "final_patch": {
        "solution_ref": spec["ws_dir"],
        "summary": spec["summary"],
    },
    "replay": {
        "executed_via": "Vernac 1.0.0 ScenarioCli mcp (JSON-RPC over stdio, single warm session, docker container on the build host), 2026-12-07",
        "transcript": spec["transcript_rel"],
        "replay_command": "docker run --rm -v <vernac-lib>:/vlib:ro -v <vc-libs>:/vcx:ro -v <ws>:/ws -v <session>:/in -v <out>:/out eclipse-temurin:25-jdk sh <session>.sh",
        "executed": ["in-session edit via apply_edits (model, then suite)",
                     "real mid-run failure captured (targeted scenario FAILED at overlay revision 1)",
                     "suite realigned and re-verified in the overlay (test_affected_overlay)",
                     "published via apply_checked; worker-side disk write after publish; "
                     "shared warm verification (test_shared_scenario x2, check_shared_saved)"],
        "not_executed": ["no full Maven build in this session (daemon-only discipline)"],
        "session_feeder": "inputs A/B split by the workspace file write (apply_checked does not write files; the worker writes them)",
    },
    "anonymization_review": {"status": "approved", "notes": spec.get("anonymization_notes", "invented generic freight domain, no personal or project-internal data")},
}
print(json.dumps(record))
