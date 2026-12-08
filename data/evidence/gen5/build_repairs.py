"""Replay Gen 4 failure classes on independent, already verified training workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, hashes, record, workspace_text, ROOT

FAULTS = {
    "query": (r"repository DirectoryRepository for DirectoryEntry", "repository DirectoryRepository DirectoryEntries"),
    "port": (r"implements ReadingProbe \{\n    configuration \{", "implements ReadingProbe configuration {"),
    "event": (r"self.emit\(SpecimenTagged.create\(parcelId, station\)\);", "event SpecimenTagged(parcelId, station);"),
    "authorization": (r'term ReviewRelease \{.*?\n\}', "term ReviewRelease;"),
}


def exercise(source, cli):
    family = source["family"]
    files = json.loads(source["response"]["content"])["files"]
    target = next(path for path in files if path.startswith("src/main/"))
    pattern, replacement = FAULTS[family]
    corrupted, count = re.subn(pattern, replacement, files[target], count=1, flags=re.S)
    if count != 1:
        raise ValueError(f"{source['id']}: mutation did not match")
    broken = {**files, target: corrupted}
    start = execute("check", cli, broken)
    proof = dict(source["real_verification"], scope="repair_overlay", start_check=start,
                 start_file_sha256=hashes(broken))
    if start.get("valid") is True:
        bad_test = execute("test", cli, broken)
        if bad_test.get("phase") != "java_compile" or not bad_test.get("diagnostics"):
            raise ValueError(f"{source['id']}: expected generated Java compilation failure")
        proof["start_test"] = bad_test
    elif not start.get("diagnostics"):
        raise ValueError(f"{source['id']}: expected model diagnostics")
    green = execute("test", cli, files)
    if green.get("outcomes") != proof["test"]["outcomes"]:
        raise ValueError(f"{source['id']}: reference repair no longer passes")
    prompt = ("Workspace profile: domain.\nThe saved workspace fails validation. "
              "Find and fix the defect without changing the model contract or the scenarios. "
              "Return only the changed file.\n\n" + workspace_text(broken))
    result = record(source["id"] + "-observed-repair", family, "one-shot-eval-protocol-bare",
                    prompt, {"files": {target: files[target]}},
                    {"scenario_ids": source["expected"]["scenario_ids"], "start_files": broken}, proof)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    folder = ROOT / "data/train"
    rows = (json.loads(line) for line in (folder / "exercises-gen4-composition-bare.jsonl").read_text().splitlines())
    selected = [row for row in rows if row["family"] in FAULTS and not row["id"].endswith(("-05", "-06"))]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda row: exercise(row, cli), selected))
    (folder / "exercises-gen5-observed-repair-bare.jsonl").write_text(
        "".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n" for row in results)
    )
    print(f"{len(results)} replayed repairs")


if __name__ == "__main__":
    main()
