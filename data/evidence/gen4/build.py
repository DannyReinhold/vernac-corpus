"""Generate and execute the Gen 4 corpus from independent model templates."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from templates import FAMILIES, ROOT, build

SHORT = (ROOT / "eval/contexts/short.md").read_text().strip()
TRAIN = ROOT / "data/train"
MUTATIONS = {
    "collection": [
        (
            "model.vernac",
            r"list KitSupplies;",
            "modifies;",
            "The contained entity's collection declaration uses an unsupported keyword.",
        ),
        (
            "model.vernac",
            r"for Kit \{",
            "for Kit;\n{",
            "The repository header ends before its declaration block.",
        ),
    ],
    "query": [
        (
            "model.vernac",
            r"} list DirectoryEntries;",
            "} list DirectoryEntries { };",
            "The collection clause must end the aggregate declaration with a semicolon.",
        ),
        (
            "model.vernac",
            r"find DirectoryEntries",
            "query DirectoryEntries",
            "The repository uses query where a find declaration is required.",
        ),
    ],
    "event": [
        (
            "model.vernac",
            r"execute java \{",
            "execute {",
            "The use-case execute body contains Java without its explicit Java marker.",
        ),
        (
            "model.vernac",
            r"recorded event",
            "recorded events",
            "The recorded event declaration uses an unsupported plural keyword.",
        ),
    ],
    "port": [
        (
            "model.vernac",
            r"Reading current\(\);",
            "behavior Reading current();",
            "The port operation has an unsupported behavior prefix.",
        ),
        (
            "model.vernac",
            r"implements ReadingProbe \{\n    configuration \{",
            "implements ReadingProbe configuration {\n    configuration {",
            "Adapter configuration must be inside the adapter body.",
        ),
    ],
    "rest": [
        (
            "model.vernac",
            r"base baseUri;",
            'base "https://example.invalid";',
            "The REST base clause requires a configuration member name.",
        ),
        (
            "model.vernac",
            r'URI baseUri from "[^"]+";',
            "URI baseUri;",
            "The adapter configuration member has no property binding.",
        ),
    ],
    "authorization": [
        (
            "model.vernac",
            r"term ReviewRelease",
            "ubiquitous term ReviewRelease",
            "The term declaration has an unsupported ubiquitous prefix.",
        ),
        (
            "model.vernac",
            r"requires (all|any) \{",
            "requires both {",
            "The authorization block uses both instead of a supported quantifier.",
        ),
    ],
    "invariant": [
        (
            "model.vernac",
            r"(?m)^(    validates \{)",
            r" rules {\n\1",
            "The aggregate declaration has an unsupported rules clause.",
        ),
        (
            "model_rules.vernac",
            r"rejects RackOverCapacity;",
            "is invalid;",
            "A scenario when clause must specify a rejection with rejects and its code.",
        ),
    ],
}


def execute(command, cli, files):
    with TemporaryDirectory() as work:
        for name, content in files.items():
            path = Path(work) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        proc = subprocess.run(
            [*cli, command, work, "domain"], capture_output=True, text=True, timeout=120
        )
        if not proc.stdout.strip():
            raise RuntimeError(proc.stderr)
        result = json.loads(proc.stdout)
        for diagnostic in result.get("diagnostics", []):
            for key in ("location", "end"):
                location = diagnostic.get(key) or {}
                if "sourceName" in location:
                    location["sourceName"] = location["sourceName"].replace(
                        work + "/", "/workspace/", 1
                    )
        return result


def hashes(files):
    return {
        name: hashlib.sha256(body.encode()).hexdigest() for name, body in files.items()
    }


def workspace_text(files):
    return "\n\n".join(
        f"File: {path}\n```vernac\n{body}```" for path, body in files.items()
    )


def record(id, family, kind, prompt, answer, expected, evidence):
    return {
        "id": id,
        "kind": "exercise",
        "split": "train",
        "language": "en",
        "vernac_version": "1.0.0",
        "focus": family,
        "family": family,
        "task_kind": kind,
        "context": {"system": SHORT, "user": prompt},
        "response": {"content": json.dumps(answer, separators=(",", ":"))},
        "expected": expected,
        "verified": True,
        "execution": "daemon_verified",
        "verification_note": "Vernac 1.0.0 ScenarioCli replay of exact workspace files.",
        "real_verification": evidence,
        "anonymization_review": {
            "status": "approved",
            "notes": "Invented training workspace.",
        },
    }


def example(family, number, cli):
    namespace, model, tests, task, scenarios = build(family, number)
    folder = namespace.replace(".", "/")
    main, suite = (
        f"src/main/vernac/{folder}/model.vernac",
        f"src/test/vernac/{folder}/model_rules.vernac",
    )
    files = {main: model, suite: tests}
    expected = {"solution": model, "scenarios": tests, "scenario_ids": list(scenarios)}
    checked = execute("check", cli, files)
    if not checked.get("valid"):
        raise ValueError(f"{family}/{number}: {checked['diagnostics'][0]['message']}")
    tested = execute("test", cli, files)
    outcomes = {f"{namespace}.WorkspaceRules.{name}": "PASSED" for name in scenarios}
    if tested.get("outcomes") != outcomes:
        raise ValueError(f"{family}/{number}: {tested}")
    proof = {
        "scope": "model_and_scenarios",
        "check": {"valid": True, "diagnostics": []},
        "test": {"outcomes": outcomes},
        "file_sha256": hashes(files),
    }
    eid = f"exercise-gen4-{family}-{number+1:02d}"
    prefix = f"Workspace profile: domain.\nNamespace: {namespace}.\n"
    body = f"{prefix}Task: {task}\n\n"
    body += "Provide exactly these files:\n" + "\n".join(f"- {p}" for p in files) + "\n"
    body += "Required scenario IDs: " + ", ".join(scenarios) + ".\n"
    body += "Scenarios must verify:\n" + "\n".join(
        f"- {name}: " + re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()
        for name in scenarios
    )
    authored = record(
        eid,
        family,
        "one-shot-eval-protocol-bare",
        body,
        {"files": files},
        expected,
        proof,
    )
    if number >= 4:
        return [authored]

    name, pattern, replacement, root_cause = MUTATIONS[family][number % 2]
    target = next(path for path in files if path.endswith("/" + name))
    broken = dict(files)
    broken[target], changed = re.subn(pattern, replacement, files[target], count=1)
    if not changed:
        raise ValueError(f"{family}/{number}: mutation did not match {pattern}")
    start = execute("check", cli, broken)
    if start.get("valid") is not False or not any(
        d["severity"] == "ERROR" for d in start["diagnostics"]
    ):
        raise ValueError(f"{family}/{number}: mutation did not fail check: {start}")
    evidence = {
        **proof,
        "scope": "repair_overlay",
        "start_check": start,
        "start_file_sha256": hashes(broken),
    }
    repair_prompt = prefix + (
        "The existing workspace fails the daemon check. Diagnose the defect and return "
        "only the changed file. Preserve public behavior and every scenario.\n\n"
    )
    repair_prompt += workspace_text(broken)
    repair = record(
        f"{eid}-repair",
        family,
        "one-shot-eval-protocol-bare",
        repair_prompt,
        {"files": {target: files[target]}},
        {
            "scenario_ids": list(scenarios),
            "start_files": broken,
        },
        evidence,
    )
    verification_prompt = prefix + (
        "Inspect the supplied saved workspace and decide whether its model check and "
        "scenarios pass. Identify the actual cause if invalid. Do not edit.\n\n"
    )
    valid = record(
        f"{eid}-valid",
        family,
        "one-shot-verdict-protocol-bare",
        verification_prompt + workspace_text(files),
        {"verdict": "valid"},
        {"workspace_files": files},
        proof,
    )
    invalid = record(
        f"{eid}-invalid",
        family,
        "one-shot-verdict-protocol-bare",
        verification_prompt + workspace_text(broken),
        {"verdict": "invalid", "root_cause": root_cause},
        {"workspace_files": broken},
        {"check": start, "file_sha256": hashes(broken)},
    )
    return authored, repair, valid, invalid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--classpath", required=True)
    parser.add_argument("--java", default="java")
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Run one workspace per family and write no records.",
    )
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    workload = [
        (family, i) for family in FAMILIES for i in range(1 if args.probe else 8)
    ]
    all_records = []
    failures = []
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures = {work: executor.submit(example, *work, cli) for work in workload}
        for work, future in futures.items():
            try:
                all_records.extend(future.result())
            except Exception as error:
                failures.append((work, error))
                print(work, str(error)[:1600], flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} replays failed")
    if not args.probe:
        for group, records in {
            "composition": [
                r
                for r in all_records
                if not r["id"].endswith(("-valid", "-invalid", "-repair"))
            ],
            "repair": [r for r in all_records if r["id"].endswith("-repair")],
            "verdict": [
                r for r in all_records if r["id"].endswith(("-valid", "-invalid"))
            ],
        }.items():
            (TRAIN / f"exercises-gen4-{group}-bare.jsonl").write_text(
                "".join(
                    json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n"
                    for r in records
                )
            )
    print(f"{len(all_records)} replayed records")


if __name__ == "__main__":
    main()
