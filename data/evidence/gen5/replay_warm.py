from pathlib import Path
from tempfile import TemporaryDirectory
import json, re, subprocess
import os
repo = Path(__file__).resolve().parents[3]

p = repo / "data/train/exercises-gen5-observed-repair-bare.jsonl"
cli = [
    os.environ.get("VERNAC_JAVA", "java"),
    "-cp",
    os.environ["VERNAC_TEST_CLASSPATH"],
    "org.vernac.compiler.pipeline.ScenarioCli",
]
wanted = {"01", "02", "03", "07"}


def dump(path, values):
    dest = repo / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("".join(json.dumps(v, ensure_ascii=False) + "\n" for v in values))


def write(base, files):
    for path, body in files.items():
        p = base / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)


for line in p.read_text().splitlines():
    exercise = json.loads(line)
    fam = exercise["family"]
    number = exercise["id"].removesuffix("-observed-repair").rsplit("-", 1)[-1]
    if number not in wanted:
        continue
    rid = "ref-gen5-" + fam + "-" + number
    changed = json.loads(exercise["response"]["content"])["files"]
    main = next(iter(changed))
    start = exercise["expected"]["start_files"]
    response = {**start, **changed}
    ns = re.search(r"^namespace ([\w.]+);", response[main], re.M)[1]
    requests = []
    results = []
    steps = []
    say = lambda msg: steps.append(
        {"type": "assistant", "train_target": True, "content": msg}
    )
    with TemporaryDirectory() as temp:
        ws = Path(temp)
        write(ws, start)
        proc = subprocess.Popen(
            [*cli, "mcp", str(ws), "domain"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

        def send(payload):
            requests.append(payload)
            proc.stdin.write(json.dumps(payload) + "\n")
            proc.stdin.flush()

        def rpc(method, params):
            send(
                {
                    "jsonrpc": "2.0",
                    "id": len(requests) + 1,
                    "method": method,
                    "params": params,
                }
            )
            line = proc.stdout.readline()
            try:
                message = json.loads(line)
            except ValueError as exc:
                raise RuntimeError(f"{fam}/{method}: {line[:1000]!r}") from exc
            assert "error" not in message, message
            results.append(message)
            return message["result"]

        def call(name, args):
            steps.append(
                {"type": "tool_call", "train_target": True, "tool": name, "args": args}
            )
            out = rpc("tools/call", {"name": name, "arguments": args})
            result = out.get("structuredContent")
            if result is None and out.get("isError"):
                result = json.loads(out["content"][0]["text"])
            assert isinstance(result, dict), out
            steps.append(
                {
                    "type": "tool_result",
                    "train_target": False,
                    "tool": name,
                    "exit": "ok",
                    "content": json.dumps(result, separators=(",", ":")),
                }
            )
            return result

        try:
            rpc(
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "corpus-recorder", "version": "1"},
                },
            )
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            tools = rpc("tools/list", {})["tools"]
            say("I will run the warm model check first to locate the compiler error.")
            before = call("check_shared_saved", {})
            if before["valid"]:
                failure = call("test_shared_affected", {"opaqueChange": True})
                assert failure.get("diagnostics") or failure.get("details"), failure
            else:
                failure = before
            diag = (failure.get("diagnostics") or failure["details"])[0]["message"].split(" expecting ", 1)[0]
            say(
                f"The compiler reports: {diag} I will repair the declaration in a private overlay and keep the existing regression scenarios."
            )
            overlay = call("open_overlay", {"revision": before["revision"]})
            client = overlay["client"]
            edits = [{"kind": "put", "path": main, "text": response[main]}]
            rev = call(
                "apply_edits",
                {"client": client, "revision": overlay["revision"], "edits": edits},
            )["revision"]
            assert call("check_overlay", {"client": client, "revision": rev})["valid"]
            after = call("test_affected_overlay", {"client": client, "revision": rev})
            outcomes = after["outcomes"]
            assert outcomes and all(v == "PASSED" for v in outcomes.values()), after
            call("apply_checked", {"client": client, "revision": rev, "edits": edits})
            write(ws, changed)
            assert call("check_shared_saved", {})["valid"]
            scenario = next(iter(outcomes))
            assert (
                call("test_shared_scenario", {"scenario": scenario})["outcomes"][
                    scenario
                ]
                == "PASSED"
            )
            call("close_overlay", {"client": client})
            say(
                f"The saved model check passes. {len(outcomes)} affected scenarios passed in the overlay, and {scenario} passed again on the saved state."
            )
        finally:
            proc.stdin.close()
            proc.wait(timeout=10)
    stem = f"data/reference/workspaces/{rid}"
    run = f"data/reference/runs/{rid}"
    write(Path(repo / stem / "start"), start)
    write(Path(repo / stem), response)
    dump(f"{run}/session-input.jsonl", requests)
    dump(f"{run}/session-output.jsonl", results)
    used = dict.fromkeys(s["tool"] for s in steps if s["type"] == "tool_call")
    defs = {t["name"]: t for t in tools}
    record = {
        "run_id": rid,
        "kind": "worker_run",
        "split": "train",
        "language": "en",
        "vernac_version": "1.0.0",
        "focus": "compiler-repair-" + fam,
        "run_type": "change",
        "task_kind": "change",
        "worker_role": "coder",
        "execution": "daemon_verified",
        "sft_export": True,
        "derived_from": exercise["id"],
        "harness_completion": {
            "execution": "authored_training_target",
            "arguments": {
                "verdict": "PASS",
                "summary": f"Applied a one-file repair. {len(outcomes)} affected scenarios passed, then the saved model check and targeted scenario passed.",
            },
        },
        "context": {
            "system": "You are a Vernac 1.0.0 modeling worker. Inspect the existing project using the available tools. Apply the smallest correct change and verify it against the acceptance criteria. Report the observed results.",
            "project": {"profile": "domain", "starting_state": f"{stem}/start"},
            "project_rules": "Use the warm workspace for checks and scenarios. Preserve the existing scenario suite.",
            "ticket": f"Ticket: Repair the compiler error in {ns}. Preserve the public surface, run the affected scenarios and verify the saved state.",
            "tool_schemas": [
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": defs[name].get("description", ""),
                        "parameters": defs[name]["inputSchema"],
                    },
                }
                for name in used
            ],
        },
        "steps": steps,
        "final_patch": {
            "solution_ref": stem,
            "summary": "Repair the syntax error without changing the existing suite.",
        },
        "acceptance": {
            "result": "accepted",
            "executed_scenarios": len(outcomes),
            "before_failure": diag,
            "after_pass": f"{len(outcomes)} affected scenarios passed; saved model check and targeted scenario passed.",
        },
        "replay": {
            "executed_via": "Vernac 1.0.0 ScenarioCli MCP, single domain session",
            "transcript": f"{run}/session-output.jsonl",
            "input": f"{run}/session-input.jsonl",
        },
        "anonymization_review": {
            "status": "approved",
            "notes": "Invented workspace and ticket.",
        },
    }
    dump(f"data/reference/{rid}.jsonl", [record])
    print(rid, len(outcomes))
