"""Grade identical saved file maps through cold CLI and persistent MCP, without inference."""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import tempfile

from runner import expand_cfg_paths, grade_ticket, load_json, materialize
from warm_daemon import WarmDaemon

EVAL = Path(__file__).resolve().parent


def replay(ticket, captures, cfg):
    warm_config = cfg.get("daemon", {}).get("mcp_argv")
    if not warm_config:
        raise ValueError("daemon.mcp_argv is required for warm replay")
    with ExitStack() as stack:
        workspace = stack.enter_context(tempfile.TemporaryDirectory(prefix="ev-mcp-replay-"))
        materialize(workspace, ticket["start"]["files"])
        daemon = stack.enter_context(WarmDaemon(warm_config, workspace))
        for index, attempt in enumerate(captures, 1):
            answer = attempt.get("answer")
            if not isinstance(answer, dict) or not isinstance(answer.get("files"), dict):
                continue
            cold_evidence, warm_evidence = {}, {}
            _, cold = grade_ticket(ticket, answer, cfg, str(EVAL), cold_evidence)
            _, warm = grade_ticket(ticket, answer, cfg, str(EVAL), warm_evidence, daemon, workspace)
            yield {"id": ticket["id"], "attempt": index,
                   "files_sha256": hashlib.sha256(json.dumps(answer["files"], sort_keys=True).encode()).hexdigest(),
                   "cold": cold, "warm": warm, "same_grade": cold["grade"] == warm["grade"],
                   "cold_evidence": cold_evidence, "warm_evidence": warm_evidence}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cfg = expand_cfg_paths(load_json(args.config))
    if not args.raw.is_dir():
        parser.error("--raw must be a capture directory")
    total = flips = 0
    with args.out.open("x") as output:
        for path in sorted(args.raw.glob("ev-acc-*.json")):
            ticket = load_json(EVAL / "tickets" / path.name)
            if ticket["kind"] == "verification":
                continue
            capture = load_json(path)
            for record in replay(ticket, capture.get("attempts") or [capture], cfg):
                total += 1
                flips += not record["same_grade"]
                output.write(json.dumps(record) + "\n")
        output.write(json.dumps({"summary": {"graded_snapshots": total, "grade_differences": flips}}) + "\n")
    if not total:
        parser.error("no scoreable captured file maps")
    print(f"{total} snapshots, {flips} cold/warm grade differences")


if __name__ == "__main__":
    main()
