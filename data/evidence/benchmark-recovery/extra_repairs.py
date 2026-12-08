"""Replay narrow source changes for remaining Gen 5 failure signatures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, hashes, record, ROOT, workspace_text

FAULTS = {
    "reserved-parameter": (r"fill\(SlotCount count\)", "fill(SlotCount load)", False),
    "repository-boundary": (r"repository RackRepository for Rack \{\}", "repository RackRepository for Rack;", False),
    "conjunction": (r"require \(self units >= 0\) else NegativeSlots\.",
                    "require (self units >= 0) and (self units <= 100) else NegativeSlots.", False),
    "wrong-limit": (r"\(self occupied units\) <= \(self capacity units\)",
                    "(self occupied units) <= (self occupied units)", True),
}


def make(task, cli):
    label, source = task
    answer = json.loads(source["response"]["content"])["files"]
    model = next(path for path in answer if path.startswith("src/main/"))
    pattern, replacement, semantic = FAULTS[label]
    damaged, n = re.subn(pattern, replacement, answer[model], count=1)
    if n != 1:
        raise ValueError(f"{label}: no mutation")
    start = {**answer, model: damaged}
    red_check = execute("check", cli, start)
    if red_check["valid"] is not semantic:
        raise ValueError(f"{label}: unexpected model check {red_check}")
    red_test = execute("test", cli, start) if semantic else {}
    if semantic and not any(v == "FAILED" for v in red_test.get("outcomes", {}).values()):
        raise ValueError(f"{label}: semantic mutant survived")
    green = execute("test", cli, answer)
    wanted = source["real_verification"]["test"]["outcomes"]
    if green.get("outcomes") != wanted:
        raise ValueError(f"{label}: fixed workspace did not pass")
    prompt = ("Workspace profile: domain.\nThe saved workspace does not satisfy its existing checks. "
              "Find the smallest implementation correction, preserve every scenario and return only the changed file.\n\n"
              + workspace_text(start))
    suffix = source["id"].rsplit("-", 1)[-1]
    result = record(f"exercise-bench-{label}-{suffix}", "invariant", "one-shot-eval-protocol-bare",
                    prompt, {"files": {model: answer[model]}},
                    {"scenario_ids": source["expected"]["scenario_ids"], "start_files": start},
                    {"scope": "repair_overlay", "check": source["real_verification"]["check"],
                     "test": {"outcomes": wanted}, "file_sha256": hashes(answer),
                     "start_check": red_check, "start_test": red_test, "start_file_sha256": hashes(start)})
    result["implementation_id"] = source["id"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    folder = ROOT / "data/train"
    rows = (json.loads(line) for line in (folder / "exercises-gen4-composition-bare.jsonl").read_text().splitlines())
    selected = [r for r in rows if r["family"] == "invariant" and r["id"].endswith(("-05", "-06"))]
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(lambda task: make(task, cli), ((label, row) for label in FAULTS for row in selected)))
    (folder / "exercises-benchmark-extra-repair-bare.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in out)
    )
    print(len(out), "replayed repair contrasts")


if __name__ == "__main__":
    main()
