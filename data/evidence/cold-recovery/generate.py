"""Replay Gen 6 cold-run fault patterns on independent training workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, hashes, record, ROOT, workspace_text

TRAIN = ROOT / "data/train"
EXPRESSIONS = "exercises-langcover-native-expressions.jsonl"
# Each fault changes one file. Scenario faults leave the production model intact.
CASES = (
    ("operator-and", EXPRESSIONS, "exercise-lc-expression-01", "main",
     r"\) && \(", ") and (", "The grouped validation uses and instead of &&."),
    ("operator-or", EXPRESSIONS, "exercise-lc-expression-02", "main",
     r"\) \|\| \(", ") or (", "The grouped validation uses or instead of ||."),
    ("scenario-area", EXPRESSIONS, "exercise-lc-expression-03", "test",
     r"given p = PanelSize\(40, 30\)", "given p = PanelSize(41, 30)", None),
    ("scenario-division", EXPRESSIONS, "exercise-lc-expression-04", "test",
     r"given p = SheetPlan\(80, 8\)", "given p = SheetPlan(81, 8)", None),
    ("scenario-reserve", EXPRESSIONS, "exercise-lc-expression-05", "test",
     r"when h.withdraw\(85\);", "when h.withdraw(86);", None),
    *(
        (f"query-guard-{variant}", "exercises-gen6-query-bare.jsonl", f"exercise-gen6-query-0-{variant}",
         "main", r"when present order by weight asc, name asc", "when order by weight asc, name asc",
         "The optional ceiling predicate's when guard is incomplete. It needs when present.")
        for variant in range(2)
    ),
    *(
        (f"adapter-mode-{variant}", "exercises-gen6-port-bare.jsonl", f"exercise-gen6-port-0-{variant}",
         "main", r"public Reading current\(\) java \{\n\s*int", "public Reading current() {\n            int",
         "The adapter implementation contains Java statements without its explicit java body marker.")
        for variant in range(2)
    ),
    *(
        (f"negation-{variant}", "exercises-gen6-query-bare.jsonl", f"exercise-gen6-query-0-{variant}",
         "main", r"require !\(self string isBlank\)", "require not (self string isBlank)",
         "The native validation negates isBlank with not instead of !.")
        for variant in range(2)
    ),
    ("mutable-field", EXPRESSIONS, "exercise-lc-expression-05", "main",
     r"mut BeanMass balance", "BeanMass balance", "The modify behavior assigns to balance, whose field declaration lacks mut."),
)


def load(name):
    return {row["id"]: row for line in (TRAIN / name).read_text().splitlines() if (row := json.loads(line))}


def replay(case, cli):
    label, filename, source_id, tree, pattern, replacement, cause = case
    source = load(filename)[source_id]
    files = json.loads(source["response"]["content"])["files"]
    changed = next(path for path in files if path.startswith(f"src/{tree}/"))
    body, hits = re.subn(pattern, replacement, files[changed], count=1)
    if hits != 1 or body == files[changed]:
        raise ValueError(f"{label}: fault did not change its target")
    start = {**files, changed: body}
    red_check = execute("check", cli, start)
    red_test = execute("test", cli, start) if red_check["valid"] else {}
    if cause and (red_check["valid"] or not red_check.get("diagnostics")):
        raise ValueError(f"{label}: expected a compiler diagnostic")
    if not cause and (not red_check["valid"] or
                      list(red_test.get("outcomes", {}).values()).count("FAILED") != 1):
        raise ValueError(f"{label}: expected exactly one failed scenario")
    green_check = execute("check", cli, files)
    green_test = execute("test", cli, files)
    wanted = source["expected"]["scenario_ids"]
    outcomes = green_test.get("outcomes", {})
    if not green_check["valid"] or {key.rsplit(".", 1)[-1] for key in outcomes} != set(wanted) or set(outcomes.values()) != {"PASSED"}:
        raise ValueError(f"{label}: restoration failed: {green_test}")
    prefix = f"exercise-bench-cold-{label}"
    original_task = source["context"]["user"].split("\nProvide exactly these files:", 1)[0].strip()
    prompt = (original_task + "\nPreserve these scenario IDs: " + ", ".join(wanted) + ". "
              "Repair the saved workspace. Return only the changed file in the files object.\n\n"
              + workspace_text(start))
    evidence = {"check": green_check, "test": green_test, "file_sha256": hashes(files)}
    repair = record(prefix + "-repair", source["family"], "one-shot-eval-protocol-bare",
                    prompt, {"files": {changed: files[changed]}}, {"scenario_ids": wanted, "start_files": start},
                    {**evidence, "scope": "repair_overlay", "start_check": red_check,
                     "start_test": red_test, "start_file_sha256": hashes(start)})
    repair["implementation_id"] = source_id
    verdicts = []
    if cause:
        for valid, workspace, check, test in ((True, files, green_check, green_test), (False, start, red_check, None)):
            label = "valid" if valid else "invalid"
            answer = {"verdict": label} if valid else {"verdict": label, "root_cause": cause}
            verdicts.append(record(prefix + "-" + label, source["family"], "one-shot-verdict-protocol-bare",
                                   "Workspace profile: domain. Assess these files. Give a valid or invalid verdict, "
                                   "with a concrete root cause if invalid. Do not edit.\n\n" + workspace_text(workspace),
                                   answer, {"workspace_files": workspace},
                                   {"check": check, "test": test, "file_sha256": hashes(workspace)}))
    return repair, verdicts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda case: replay(case, cli), CASES))
    for kind, rows in (("repair", [repair for repair, _ in results]),
                       ("verdict", [row for _, pair in results for row in pair])):
        path = TRAIN / f"exercises-benchmark-cold-{kind}-bare.jsonl"
        path.write_text("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows))
        print(f"{kind}: {len(rows)}")


if __name__ == "__main__":
    main()
