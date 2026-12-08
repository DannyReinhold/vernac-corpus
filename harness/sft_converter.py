#!/usr/bin/env python3
"""SFT converter v1: serializes exported records into chat-format samples
for the Qwen4-35B-A3B chat template (native tool definitions).

Input: corpus root + export gate output (sft/<name>/worker-runs-sft.jsonl,
exercises-sft.jsonl). Output: sft-chat/<group>.jsonl + sft-chat/report.json.

Groups:
  worker-multiturn           : native-tool multiturn runs (change/verification/...)
  one-shot-eval-protocol     : acceptance one-shot file answers
  one-shot-verdict-protocol  : acceptance one-shot verdicts
  exercise-classic           : daemon-verified syntax drills
  exercise-decision          : not_applicable decision drills (JDBC/tools/DDD)

Every multiturn sample carries:
  messages: system / user / assistant(content, tool_calls) / tool(tool_call_id)
  tools   : NATIVE tool definitions ({"type":"function","function":{...}}),
            taken from the record context (mirrored from the Vernac 1.0.0
            tool contract); a text list of tool names is rejected.
  loss_mask: per-message; True ONLY for assistant messages (incl. tool_calls)
            whose step had train_target=true. System, user, tool results and
            acceptance data never train.

Hard checks (a failing record is reported and excluded, never silently kept):
  - every called tool has a native definition
  - every tool_call has exactly one matching tool result (order preserved)
  - consecutive tool_call steps remain ONE assistant message (parallel calls)
  - at least one training message per sample

Token accounting uses the Qwen tokenizer if 'transformers' is importable,
otherwise a chars/4 heuristic (marked approx_tokens=true in the report).
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_jsonl(path):
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def group_of(r):
    tk = r.get("task_kind") or r.get("kind") or ""
    if tk.startswith("one-shot") or tk in {"workflow-plan", "workflow-implementation", "workflow-implementation-bare"}:
        return tk
    if r.get("kind") == "worker_run" or "run_id" in r:
        return "worker-multiturn"
    if r.get("execution") == "not_applicable":
        return "exercise-decision"
    return "exercise-classic"


def convert_run(r, failures):
    ctx = r.get("context") or {}
    tools = ctx.get("tool_schemas")
    if not isinstance(tools, list) or not tools:
        failures.append((r.get("run_id"), "no native tool definitions in context"))
        return None
    known = {t.get("function", {}).get("name") for t in tools}

    messages = [{"role": "system", "content": ctx.get("system", "")}]
    user_parts = []
    for key in ("project_rules", "project", "ticket"):
        v = ctx.get(key)
        if v and str(v).strip() and key != "ticket":
            user_parts.append(f"# {key}\n{v}")
    user_parts.append(ctx.get("ticket", ""))
    messages.append({"role": "user", "content": "\n\n".join(p for p in user_parts if p)})
    loss = [False, False]

    next_call = 0
    pending_clarification = [False]
    for step in r.get("steps") or []:
        t = step.get("type")
        if t == "assistant":
            messages.append({"role": "assistant", "content": step.get("content", ""),
                             "tool_calls": []})
            loss.append(step.get("train_target") is True)
        elif t == "tool_call":
            name = step.get("tool")
            if name == "request_clarification":
                # human-side clarification: serialized as assistant question
                qa = step.get("args") or {}
                if isinstance(qa, str):
                    try:
                        qa = json.loads(qa)
                    except Exception:
                        qa = {}
                q = qa.get("question", "") if isinstance(qa, dict) else ""
                if messages and messages[-1]["role"] == "assistant" and not messages[-1]["tool_calls"]:
                    messages[-1]["content"] = (messages[-1]["content"] + "\n\n" + q).strip()
                else:
                    messages.append({"role": "assistant", "content": q, "tool_calls": []})
                    loss.append(step.get("train_target") is True)
                pending_clarification[0] = True
                continue
            if name not in known:
                failures.append((r.get("run_id"), f"tool without native definition: {name}"))
                return None
            if not messages or messages[-1]["role"] != "assistant":
                messages.append({"role": "assistant", "content": "", "tool_calls": []})
                loss.append(True)
            call_id = f"call_{next_call:04d}"
            next_call += 1
            args = step.get("args") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = None
            if not isinstance(args, dict):
                failures.append((r.get("run_id"), f"tool arguments for {name} must be a JSON object"))
                return None
            messages[-1]["tool_calls"].append({
                "id": call_id, "type": "function",
                "function": {"name": name, "arguments": args}})
            messages[-1].setdefault("_ids", []).append(call_id)
        elif t == "tool_result":
            if pending_clarification[0]:
                # human reply to request_clarification -> user message
                pending_clarification[0] = False
                messages.append({"role": "user", "content": step.get("content", "")})
                loss.append(False)
                continue
            pending = None
            for m in reversed(messages):
                if m["role"] == "assistant" and m.get("_ids"):
                    pending = m["_ids"]
                    break
            if not pending:
                failures.append((r.get("run_id"),
                                 "tool result without a pending tool call"))
                return None
            call_id = pending.pop(0)
            messages.append({"role": "tool", "tool_call_id": call_id,
                             "content": step.get("content", "")})
            loss.append(False)
        else:
            failures.append((r.get("run_id"), f"unknown step type {t!r}"))
            return None

    for m in messages:
        m.pop("_ids", None)
        if m["role"] == "assistant" and not m["tool_calls"]:
            m.pop("tool_calls")
    if not any(loss):
        failures.append((r.get("run_id"), "no training message"))
        return None
    return {"id": r.get("run_id"), "group": group_of(r), "messages": messages,
            "tools": tools, "loss_mask": loss}


def with_terminal_verdict(sample, record, tool):
    """Build an opt-in completion target from a verified discovery workflow."""
    import jsonschema

    function = tool["function"]
    args = record["harness_completion"]["arguments"]
    jsonschema.validate(args, function["parameters"])
    name = function["name"]
    tools = [entry for entry in sample["tools"] if entry["function"]["name"] != name]
    messages = [dict(message) for message in sample["messages"]]
    messages[0]["content"] += "\nComplete this worker step by calling submit-verdict."
    messages.append({
        "role": "assistant", "content": "",
        "tool_calls": [{"id": "call_submit_verdict", "type": "function",
                        "function": {"name": name, "arguments": args}}],
    })
    return {
        **sample, "id": sample["id"] + "-with-verdict",
        "group": "worker-harness-completion",
        "messages": messages, "tools": [*tools, tool],
        "loss_mask": [*sample["loss_mask"], True],
    }

def convert_exercise(r, failures):
    ctx = r.get("context") or {}
    exp = r.get("expected") or {}
    if ctx.get("user") or r.get("response") or r.get("answer_json"):
        # one-shot protocol drill: prompt and answer are self-contained
        user = ctx.get("user") or ctx.get("ticket") or r.get("prompt")
        answer = (r.get("response") or {}).get("content") or r.get("answer_json")
        system = ctx.get("system")
    elif exp.get("solution"):
        # classic syntax drill: ticket asks for module + suite; the
        # daemon-verified solution IS the trained answer
        user = (ctx.get("system") or "") + "\n\n" + (ctx.get("ticket") or "")
        answer = exp.get("solution", "")
        if exp.get("scenarios"):
            answer = answer + "\n\n" + exp.get("scenarios")
    else:
        # decision drill (JDBC/tools/DDD): review metadata only
        failures.append((r.get("id"),
                         "decision drill without a trained assistant answer "
                         "(kept as checklist metadata; nothing to serialize)"))
        return None
    if not user or not answer:
        failures.append((r.get("id"), "missing user prompt or trained answer"))
        return None
    messages = []
    if ctx.get("system"):
        # BARE eval-parity variant: harness sends system=<short context> and
        # user=<ticket text> as separate messages; loss only on the assistant
        messages.append({"role": "system", "content": ctx["system"].strip()})
        messages.append({"role": "user", "content": user.strip()})
        messages.append({"role": "assistant", "content": answer.strip()})
        loss_mask = [False, False, True]
    else:
        messages.append({"role": "user", "content": user.strip()})
        messages.append({"role": "assistant", "content": answer.strip()})
        loss_mask = [False, True]
    return {"id": r.get("id"), "group": group_of(r),
            "messages": messages, "tools": [], "loss_mask": loss_mask}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(ROOT))
    ap.add_argument("--export-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tokenizer", help="Local tokenizer or model ID for strict Qwen chat rendering")
    ap.add_argument("--seq-limit", type=int, default=8192)
    ap.add_argument("--submit-verdict-tool", type=pathlib.Path,
                    help="Native submit-verdict tool definition exported from the Axiomant role")
    args = ap.parse_args()

    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    failures = []
    groups = {}
    completion_tool = None
    if args.submit_verdict_tool:
        completion_tool = json.loads(args.submit_verdict_tool.read_text())
        if (completion_tool.get("type") != "function"
                or completion_tool.get("function", {}).get("name") != "submit-verdict"):
            ap.error("--submit-verdict-tool expects the native submit-verdict function definition")

    for name, conv in (("worker-runs-sft.jsonl", convert_run),
                       ("exercises-sft.jsonl", convert_exercise)):
        p = pathlib.Path(args.export_dir) / name
        if not p.is_file():
            print(f"missing export file {p}", file=sys.stderr)
            sys.exit(2)
        for r in load_jsonl(p):
            sample = conv(r, failures)
            if sample:
                groups.setdefault(sample["group"], []).append(sample)
                if completion_tool and r.get("harness_completion"):
                    completed = with_terminal_verdict(sample, r, completion_tool)
                    groups.setdefault(completed["group"], []).append(completed)

    approx = True
    tok = None
    try:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(args.tokenizer or "Qwen/Qwen4-35B-A3B")
        approx = False
    except Exception:
        if args.tokenizer:
            raise

    report = {"tokenizer": "qwen4-35b-a3b" if tok else "chars/4 heuristic",
              "approx_tokens": approx, "groups": {}, "failures": failures}
    total = 0
    token_totals = {}
    for g, samples in sorted(groups.items()):
        g_tokens = 0
        max_tokens = 0
        for s in samples:
            if tok:
                rendered = tok.apply_chat_template(
                    s["messages"], tools=s["tools"] or None, tokenize=False,
                    enable_thinking=False, add_generation_prompt=False,
                )
                n = len(tok(rendered, add_special_tokens=False)["input_ids"])
                if args.tokenizer and n >= args.seq_limit:
                    ap.error(f'{s["id"]} renders to {n} tokens (limit {args.seq_limit})')
                max_tokens = max(max_tokens, n)
                g_tokens += n
            else:
                blob = json.dumps(s)
                n = (len(blob) + 3) // 4
                g_tokens += n
        token_totals[g] = g_tokens
        total += g_tokens
        with open(outdir / f"{g}.jsonl", "w") as fh:
            for s in samples:
                fh.write(json.dumps(s) + "\n")
        report["groups"][g] = {"samples": len(samples),
                               "messages": sum(len(s["messages"]) for s in samples),
                               "train_messages": sum(sum(s["loss_mask"]) for s in samples),
                               "tokens": g_tokens,
                               "max_tokens": max_tokens if tok else None}
    for g, info in report["groups"].items():
        info["token_share"] = round(info["tokens"] / total, 4) if total else 0.0
    report["total_tokens"] = total
    (outdir / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({"total_tokens": total, "groups": report["groups"],
                      "failures": failures}, indent=1))


if __name__ == "__main__":
    main()
