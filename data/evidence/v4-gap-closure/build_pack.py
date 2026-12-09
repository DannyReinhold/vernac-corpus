"""Generate verified closure examples without reusing acceptance workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import re

from contracts import CASES
from replay import fixture, runtime
from build import ROOT

HERE = Path(__file__).resolve().parent
REPAIR_SPEC = importlib.util.spec_from_file_location("verified_repair", HERE.parent / "hard-skills-v4/replay.py")
verified_repair = importlib.util.module_from_spec(REPAIR_SPEC)
REPAIR_SPEC.loader.exec_module(verified_repair)


def mutation(case, index):
    text = case.model
    if case.family == "port":
        if index % 3 == 0:
            return "construction", re.sub(r"\(Reading tenths: (\d+)\)", r"Reading(\1)", text, count=1)
        if index % 3 == 1:
            return "signature", text.replace("port ReadingProbe {\n    Reading current()", "port ReadingProbe {\n    int current()", 1)
        return "configuration", text.replace("self.offset()", "self.bias()", 1)
    if case.family == "service":
        if index % 2:
            return "undeclared-result", text.replace("Score score) uses", "UnspecifiedScore score) uses", 1)
        return "result-arity", text.replace("Result.of(id, self.rating()", "Result.of(self.rating()", 1)
    if index % 3 == 0:
        return "self-binding", text.replace("(self limit units)", "(limit units)", 1)
    if index % 3 == 1:
        return "enum-qualifier", re.sub(r"self stage = Stage (\w+)\.", r"self stage = \1.", text, count=1)
    return "local-binding", text.replace("require (effective ", "require (efficiency ", 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda case: fixture(case, cli), CASES))
    print("first drafts and executed scenarios:", len(rows), sum(len(c.scenarios) for c in CASES), flush=True)
    verified = runtime(CASES, args.java, args.classpath, lambda case: list(map(str, case.probe)))
    transcript = HERE / "runtime-results.txt"
    print("independent runtime assertions:", sum(len(names) for names, _ in verified.values()), flush=True)
    jobs = []
    counts = {}
    for case, row in zip(CASES, rows):
        index = counts.get(case.family, 0)
        counts[case.family] = index + 1
        label, broken = mutation(case, index)
        evidence = row["real_verification"]
        jobs.append((case, f"v6-{label}", broken, dict(evidence)))
        row["expected"]["runtime_checks"] = verified[case.id][0]
        evidence["transcript"] = transcript.relative_to(ROOT).as_posix()
    with ThreadPoolExecutor(max_workers=6) as pool:
        repairs = list(pool.map(lambda job: verified_repair.repair(*job, cli), jobs))
    transcript.write_text("".join(line + "\n" for _, lines in verified.values() for line in lines))
    print("red/green repairs:", len(repairs), flush=True)
    for stem, records in (("exercises-v6-first-draft", rows), ("exercises-benchmark-v6-repair", repairs)):
        for family in sorted({row["family"] for row in records}):
            (ROOT / "data/train" / f"{stem}-{family}-bare.jsonl").write_text(
                "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                        for row in records if row["family"] == family))


if __name__ == "__main__":
    main()
