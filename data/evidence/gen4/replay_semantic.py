"""Generate one-file repairs for regressions that survive the model check."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from build import execute, hashes, record, workspace_text
from templates import ROOT

MUTATIONS = {
    "collection": (".pieces() + component.amount().pieces()", ".pieces()"),
    "query": ("self status = ListingPhase OPEN.", "self status = ListingPhase CLOSED."),
    "event": (".total() + 1", ".total() + 2"),
    "authorization": (
        "self phase = ReviewPhase RELEASED.",
        "self phase = ReviewPhase DRAFT.",
    ),
    "invariant": ("self occupied = count.", "self occupied = self occupied."),
}


def make_record(source, cli):
    family = source["family"]
    files = json.loads(source["response"]["content"])["files"]
    target = next(path for path in files if path.startswith("src/main/"))
    valid, bug = MUTATIONS[family]
    assert files[target].count(valid) == 1, (family, valid)
    broken = {**files, target: files[target].replace(valid, bug)}
    check = execute("check", cli, broken)
    assert check["valid"] is True, check
    test = execute("test", cli, broken)
    outcomes = test.get("outcomes") or {}
    failures = [
        key.rsplit(".", 1)[-1] for key, value in outcomes.items() if value == "FAILED"
    ]
    assert failures, (family, test)
    prompt = "Workspace profile: domain.\nThe saved model check passes, but the following existing scenarios fail: " + ", ".join(
        sorted(failures)
    ) + ". Repair the implementation without weakening any scenario. " "Return only the changed file.\n\n" + workspace_text(
        broken
    )
    return record(
        source["id"] + "-semantic-repair",
        family,
        "one-shot-eval-protocol-bare",
        prompt,
        {"files": {target: files[target]}},
        {"scenario_ids": source["expected"]["scenario_ids"], "start_files": broken},
        {
            **source["real_verification"],
            "scope": "repair_overlay",
            "start_check": {"valid": True, "diagnostics": []},
            "start_test": {"outcomes": outcomes},
            "start_file_sha256": hashes(broken),
        },
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--classpath", required=True)
    parser.add_argument("--java", default="java")
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    folder = ROOT / "data/train"
    with (folder / "exercises-gen4-composition-bare.jsonl").open() as source:
        records = [
            row
            for row in map(json.loads, source)
            if row["family"] in MUTATIONS and row["id"].endswith(("-05", "-06", "-07"))
        ]
    with ThreadPoolExecutor(max_workers=5) as executor:
        repairs = list(executor.map(lambda source: make_record(source, cli), records))
    path = folder / "exercises-gen4-semantic-repair-bare.jsonl"
    path.write_text(
        "".join(
            json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n"
            for r in repairs
        )
    )
    print(len(repairs), "replayed semantic repairs")


if __name__ == "__main__":
    main()
