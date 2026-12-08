"""Generate exact repairs and paired verdicts for recurring composition faults."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, hashes, record, ROOT, workspace_text

FAULTS = {
    "query": (r"ListingWeight minimum, ListingWeight\? ceiling", "ListingWeight? minimum, ListingWeight? ceiling",
              "The required minimum was declared optional but its comparison has no when present guard."),
    "entity": (r"mut KitSupplies components", "mut KitSupply[] components",
               "The component field uses Java array syntax instead of the declared Vernac collection type."),
    "service": (r"public int (peak|average|bulkCount)\(", r"read int \1(",
                 "The service operation uses an aggregate read modifier instead of a service visibility declaration."),
    "port": (r'int offsetTenths from "[^"]+";', "int offsetTenths;",
             "The adapter declares offsetTenths without a property binding."),
    "rest": (r"base baseUri;", 'base "https://example.invalid";',
             "The REST base clause requires the declared configuration member rather than a URL literal."),
    "authorization": (r"term ReviewRelease \{.*?\n\}", "term ReviewRelease;",
                      "The term declaration is missing its description block."),
    "event": (r"recorded event SpecimenTagged", "recorded value SpecimenTagged",
              "The recorded declaration uses value where the event keyword is required."),
}
TARGET_SHAPE = {"query": 0, "entity": 1, "service": 2, "port": 0, "rest": 1, "authorization": 2, "event": 0}


def build(source, cli):
    family = source["family"]
    original = json.loads(source["response"]["content"])["files"]
    model = next(path for path in original if path.startswith("src/main/"))
    before = dict(original)
    pattern, replacement, cause = FAULTS[family]
    before[model], count = re.subn(pattern, replacement, original[model], count=1, flags=re.S)
    if count != 1:
        raise ValueError(f"{source['id']}: mutation did not match")
    red = execute("check", cli, before)
    if red.get("valid") is not False or not red.get("diagnostics"):
        raise ValueError(f"{source['id']}: expected a real compiler failure")
    green = execute("test", cli, original)
    outcome = source["real_verification"]["test"]["outcomes"]
    if green.get("outcomes") != outcome:
        raise ValueError(f"{source['id']}: restored model no longer passes")
    case = source["id"].replace("exercise-gen6-", "exercise-bench-")
    evidence = {"check": source["real_verification"]["check"], "test": {"outcomes": outcome},
                "scope": "repair_overlay", "file_sha256": hashes(original),
                "start_check": red, "start_file_sha256": hashes(before)}
    repair = record(case + "-repair", family, "one-shot-eval-protocol-bare",
                    "Workspace profile: domain.\nThe saved model check fails. Preserve the existing contract and "
                    "all scenarios. Return only the changed file.\n\n" + workspace_text(before),
                    {"files": {model: original[model]}},
                    {"scenario_ids": source["expected"]["scenario_ids"], "start_files": before}, evidence)
    repair["implementation_id"] = source["id"]
    prompt = ("Workspace profile: domain.\nInspect the supplied workspace. Report valid only if the model "
              "check and every scenario pass. For invalid give the actual cause. Do not edit.\n\n")
    verdicts = []
    for label, files, check in (("valid", original, evidence["check"]), ("invalid", before, red)):
        answer = {"verdict": label, **({"root_cause": cause} if label == "invalid" else {})}
        verdicts.append(record(case + "-" + label, family, "one-shot-verdict-protocol-bare",
                               prompt + workspace_text(files), answer, {"workspace_files": files},
                               {"check": check, "file_sha256": hashes(files),
                                "test": {"outcomes": outcome} if label == "valid" else None}))
    return repair, verdicts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    folder = ROOT / "data/train"
    selected = []
    for family, shape in TARGET_SHAPE.items():
        rows = [json.loads(line) for line in (folder / f"exercises-gen6-{family}-bare.jsonl").read_text().splitlines()]
        selected.extend(row for row in rows if row["id"].rsplit("-", 2)[1] == str(shape))
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda row: build(row, cli), selected))
    for name, rows in (("repair", [r for r, _ in results]),
                       ("verdict", [v for _, verdicts in results for v in verdicts])):
        (folder / f"exercises-benchmark-{name}-bare.jsonl").write_text(
            "".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n" for row in rows))
    print(len(results), "repairs and", 2 * len(results), "paired verdicts")


if __name__ == "__main__":
    main()
