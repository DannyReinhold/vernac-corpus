"""Generate and execute the v5 workflow and diagnosis corpus."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import re

from contracts import CASES
from replay import fixture, runtime, source_files
from build import hashes, record, ROOT, workspace_text

HERE = Path(__file__).resolve().parent
REPAIR_SPEC = importlib.util.spec_from_file_location("verified_repair", HERE.parent / "hard-skills-v4/replay.py")
verified_repair = importlib.util.module_from_spec(REPAIR_SPEC)
REPAIR_SPEC.loader.exec_module(verified_repair)
exact_replace = verified_repair.exact_replace


def probe_args(case):
    return [",".join(map(str, value)) if isinstance(value, list) else str(value)
            for value in case.probe]


def damage(case, index):
    text = case.model
    if case.family == "entity":
        if index % 3 == 0:
            return "binding", exact_replace(text, "self.plans().byId(planId)", "self.repository().byId(planId)"), "The use case calls an undeclared repository accessor."
        if index % 3 == 1:
            return "wrong-id", exact_replace(text, "self.plans().byId(planId)", "self.plans().byId(placementId)"), "The repository expects the plan ID, but the call passes the placement ID."
        return "collection-type", exact_replace(text, "mut Placements placements", "mut Placement[] placements"), "The aggregate field must use the declared Vernac collection type."
    if case.family == "event":
        if index % 2:
            return "body-mode", exact_replace(text, "    execute java {", "    execute vernac {"), "Java statements were placed in a native Vernac body."
        return "payload", exact_replace(text, "(event count)", "(event total)"), "The listener reads total, which is not a field of the event payload."
    if case.family == "rest":
        if index % 3 == 0:
            return "error-block", exact_replace(text, "errors {", "rejection {"), "The adapter uses the wrong declaration for its error rules."
        if index % 3 == 1:
            pattern = r"then fail (local|remote) [A-Z_]+ "
            return "category", re.sub(pattern, r"then fail \1 ", text, count=1), "The fail rule omits the integration error category."
        return "request-path", exact_replace(text, 'path "id" <- id;', 'path "id" = id;'), "The REST path parameter uses the wrong binding operator."
    if index % 2:
        binding = re.search(r"uses WorkRepository (\w+)", text).group(1)
        return "binding", exact_replace(text, f"self.{binding}().byId(id)", "self.repository().byId(id)"), "The use case calls an accessor other than its declared repository binding."
    return "role", exact_replace(text, f"role {case.namespace}.Observer", "role Observer"), "The role key must be qualified."


def verdicts(case, repair_row, cause):
    evidence = repair_row["real_verification"]
    files = source_files(case)
    broken = repair_row["expected"]["start_files"]
    if evidence["start_check"]["valid"]:
        return []
    prompt = ("Workspace profile: domain. Assess the supplied saved workspace. Return a valid or invalid "
              "verdict, with a specific source-level cause when invalid. Do not edit.\n\n")
    prefix = f"exercise-bench-v5-verdict-{case.family}-{case.domain}"
    return [
        record(prefix + "-valid", case.family, "one-shot-verdict-protocol-bare",
               prompt + workspace_text(files), {"verdict": "valid"}, {"workspace_files": files},
               {"check": evidence["check"], "test": evidence["test"], "file_sha256": hashes(files)}),
        record(prefix + "-invalid", case.family, "one-shot-verdict-protocol-bare",
               prompt + workspace_text(broken), {"verdict": "invalid", "root_cause": cause},
               {"workspace_files": broken},
               {"check": evidence["start_check"], "test": None, "file_sha256": hashes(broken)}),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda case: fixture(case, cli), CASES))
    print("first drafts and executed scenarios:", len(rows), sum(len(c.scenarios) for c in CASES), flush=True)
    checked = runtime(CASES, args.java, args.classpath, probe_args)
    transcript = HERE / "runtime-results.txt"
    print("independent runtime assertions:", sum(len(names) for names, _ in checked.values()), flush=True)
    counts, jobs = {}, []
    for case, row in zip(CASES, rows):
        index = counts.get(case.family, 0)
        counts[case.family] = index + 1
        verified = row["real_verification"]
        if index < 6:
            label, broken, cause = damage(case, index)
            jobs.append((case, f"v5-{label}", broken, dict(verified), cause))
        row["expected"]["runtime_checks"] = checked[case.id][0]
        verified["transcript"] = transcript.relative_to(ROOT).as_posix()
    with ThreadPoolExecutor(max_workers=8) as pool:
        repairs = list(pool.map(lambda job: verified_repair.repair(*job[:4], cli), jobs))
    for row in repairs:
        row["id"] = row["id"].replace("exercise-bench-", "exercise-bench-transfer-", 1)
    pairs = [row for (case, _, _, _, cause), repaired in zip(jobs, repairs)
             for row in verdicts(case, repaired, cause)]
    print("red/green repairs and balanced verdict rows:", len(repairs), len(pairs), flush=True)

    transcript.write_text("".join(line + "\n" for _, lines in checked.values() for line in lines))
    out = ROOT / "data/train"
    for stem, records in (("exercises-v5-first-draft", rows),
                          ("exercises-benchmark-v5-repair", repairs),
                          ("exercises-benchmark-v5-verdict", pairs)):
        for family in sorted({row["family"] for row in records}):
            (out / f"{stem}-{family}-bare.jsonl").write_text(
                "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                        for row in records if row["family"] == family))


if __name__ == "__main__":
    main()
