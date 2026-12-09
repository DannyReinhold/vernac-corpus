"""Reproduce misleading scenario expectations against working models."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json

from contracts import CASES
from replay import source_files
from build import execute, hashes, record, ROOT, workspace_text


CHANGES = {
    "entity": ("expect (plan used units == 2);", "expect (plan used units == 3);"),
    "event": ("expect (tracker readings units == 3);", "expect (tracker readings units == 4);"),
    "rest": ('expect (code string == "A-2");', 'expect (code string == "B-2");'),
    "authorization": ("expect item.phase equals WorkPhase.RELEASED;", "expect item.phase equals WorkPhase.DRAFT;"),
}


def replay(case, cli):
    files = source_files(case)
    _, suite = files
    original, changed = CHANGES[case.family]
    if files[suite].count(original) != 1:
        raise ValueError(f"{case.id}: unexpected mutation anchor")
    broken = {**files, suite: files[suite].replace(original, changed)}
    red_check = execute("check", cli, broken)
    red = execute("test", cli, broken)
    green = execute("test", cli, files)
    required = {f"{case.namespace}.ContractRules.{name}" for name in case.scenarios}
    if (red_check.get("valid") is not True or list(red.get("outcomes", {}).values()).count("FAILED") != 1
            or set(red["outcomes"]) != required or green.get("outcomes") != dict.fromkeys(required, "PASSED")):
        raise ValueError(f"{case.id}: wrong semantic contrast: {red}, {green}")
    result = record(
        f"exercise-bench-transfer-scenario-{case.family}", case.family, "one-shot-eval-protocol-bare",
        "Workspace profile: domain. Repair the supplied workspace while preserving the original "
        "contract and scenario IDs. Return only the file that needs a change.\n\n"
        + case.task + "\n\n" + workspace_text(broken),
        {"files": {suite: files[suite]}}, {"scenario_ids": list(case.scenarios), "start_files": broken},
        {"scope": "repair_overlay", "check": execute("check", cli, files), "test": green,
         "file_sha256": hashes(files), "start_check": red_check, "start_test": red,
         "start_file_sha256": hashes(broken)},
    )
    result["implementation_id"] = case.id
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    seeds = [next(case for case in CASES if case.family == family) for family in CHANGES]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda case: replay(case, cli), seeds))
    path = ROOT / "data/train/exercises-benchmark-v5-repair-scenario-bare.jsonl"
    path.write_text("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows))
    print("scenario-only repairs:", len(rows))


if __name__ == "__main__":
    main()
