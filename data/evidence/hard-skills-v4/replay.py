"""Verify new first-draft answers, focused additions and restored workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

from cases import CASES

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "implementation"))
from replay import fixture, runtime, source_files
from build import execute, hashes, record, ROOT, workspace_text


def arguments(case):
    return [str(value) for value in case.probe]


def exact_replace(text, old, new):
    if old not in text or old == new:
        raise ValueError(f"mutation anchor missing: {old}")
    return text.replace(old, new, 1)


def faults(case):
    model = case.model
    if case.family == "entity":
        return (("array", model.replace("mut Placements placements", "mut Placement[] placements", 1)),
                ("generic", model.replace("mut Placements placements", "mut collection<PlacementId> placements", 1)))
    if case.family == "service":
        return (("collection", model.replace("mut Parcels parcels", "mut Parcel[] parcels", 1)),
                ("binding", model.replace("self.ledger()", "self.repository()")))
    if case.family == "rest":
        return (("category", re.sub(r"then fail (local|remote) [A-Z_]+ ", r"then fail \1 ", model, count=1)),
                ("error-block", exact_replace(model, "errors {", "rejection {")))
    if case.family == "authorization":
        return (("role", model.replace(f"role {case.namespace}.Observer", "role Observer", 1)),
                ("parameter", model.replace(".byId(id)", ".byId(self.id())", 1)))
    return (("receiver", model.replace("(self limit units)", "(limit units)", 1)),)


def focused(case, cli):
    """Supply the validated model context with one meaningful declaration removed."""
    source = source_files(case)
    path, tests = source
    model = source[path]
    start_marker = {"entity": "entity Placement[", "service": "service BatchRating behavior",
                    "authorization": "permission DeskPermissions", "rest": "adapter StockHttp implements",
                    "invariant": "aggregate Trial["}[case.family]
    start_at = model.index(start_marker)
    prefix = model[:start_at]
    context_path = path.replace("model.vernac", "existing.vernac")
    addition = f"namespace {case.namespace};\n\n" + model[start_at:]
    start = {context_path: prefix, tests: source[tests]}
    restored = {**start, path: addition}
    check = execute("check", cli, restored)
    test = execute("test", cli, restored)
    outcomes = test.get("outcomes", {})
    if not check["valid"] or outcomes != {
        f"{case.namespace}.ContractRules.{name}": "PASSED" for name in case.scenarios
    }:
        raise ValueError(f"{case.id}: completion did not restore the expected scenarios: {test}")
    return record(
        case.id.replace("exercise-impl-", "exercise-bench-v4-complete-"), case.family, "one-shot-eval-protocol-bare",
        "Workspace profile: domain. Complete the missing declarations in the supplied partial workspace. "
        f"Create only {path}. Leave the existing model and scenarios unchanged.\n\n"
        + case.task + "\n\n" + workspace_text(start),
        {"files": {path: addition}}, {"scenario_ids": list(case.scenarios), "start_files": start},
        {"scope": "completion_overlay", "check": check, "test": {"outcomes": outcomes},
         "file_sha256": hashes(restored), "start_file_sha256": hashes(start)},
    )


def repair(case, label, broken, verified, cli):
    source = source_files(case)
    main = next(iter(source))
    prefix = f"namespace {case.namespace};\n\n"
    if source[main] == prefix + broken:
        raise ValueError(f"{case.id}: unchanged mutation {label}")
    start = {**source, main: prefix + broken}
    check = execute("check", cli, start)
    test = execute("test", cli, start) if check["valid"] else {}
    if check["valid"] and test.get("phase") != "java_compile":
        raise ValueError(f"{case.id}: expected a compiler or generated-code failure for {label}")
    if not (check if not check["valid"] else test).get("diagnostics"):
        raise ValueError(f"{case.id}: missing diagnostic for {label}")
    row = record(
        case.id.replace("exercise-impl-", "exercise-bench-v4-") + "-" + label, case.family,
        "one-shot-eval-protocol-bare",
        "Workspace profile: domain. Repair the supplied workspace while preserving its contract and scenario IDs. "
        "Return only the changed file in the files object.\n\n" + case.task + "\n\n" + workspace_text(start),
        {"files": {main: source[main]}}, {"scenario_ids": list(case.scenarios), "start_files": start},
        {**verified, "scope": "repair_overlay", "start_check": check,
         "start_test": test, "start_file_sha256": hashes(start)},
    )
    row["implementation_id"] = case.id
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda case: fixture(case, cli), CASES))
    print("first drafts and scenarios passed:", len(rows), sum(len(c.scenarios) for c in CASES), flush=True)
    checked = runtime(CASES, args.java, args.classpath, arguments)
    transcript = HERE / "runtime-results.txt"
    transcript.write_text("".join(line + "\n" for _, lines in checked.values() for line in lines))
    print("independent runtime assertions:", sum(len(names) for names, _ in checked.values()), flush=True)
    repairs = []
    jobs = []
    counts = {}
    for case, row in zip(CASES, rows):
        counts[case.family] = counts.get(case.family, 0) + 1
        verified = row["real_verification"]
        if case.id in checked:
            row["expected"]["runtime_checks"] = checked[case.id][0]
            verified["transcript"] = transcript.relative_to(ROOT).as_posix()
        # Alternate mutations over the eight examples in each family. Preserve a red/green contrast
        # for each workspace without introducing two nearly identical repairs for it.
        mutations = faults(case)
        label, broken = mutations[(counts[case.family] - 1) % len(mutations)]
        evidence = {k: v for k, v in verified.items() if k != "transcript"}
        jobs.append((case, label, broken, evidence))
    with ThreadPoolExecutor(max_workers=8) as pool:
        repairs = list(pool.map(lambda job: repair(*job, cli), jobs))
    with ThreadPoolExecutor(max_workers=8) as pool:
        completions = list(pool.map(lambda case: focused(case, cli), CASES))
    print("red/green repairs:", len(repairs), flush=True)
    out = ROOT / "data/train"
    for name, records in (("exercises-v4-first-draft", rows),
                          ("exercises-benchmark-v4-completion", completions),
                          ("exercises-benchmark-v4-repair", repairs)):
        for family in sorted({row["family"] for row in records}):
            (out / f"{name}-{family}-bare.jsonl").write_text(
                "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                        for row in records if row["family"] == family))


if __name__ == "__main__":
    main()
