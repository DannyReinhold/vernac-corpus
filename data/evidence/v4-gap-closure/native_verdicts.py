"""Publish paired verdicts for verified, qualified native expressions."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gen4"))
from build import record, ROOT, workspace_text, hashes

CAUSES = {
    "self-binding": "The aggregate field limit is read without a self receiver.",
    "enum-qualifier": "The state assignment refers to an enum member without its Stage qualifier.",
    "local-binding": "The guard refers to efficiency, but the declared local is effective.",
}


def main():
    directory = ROOT / "data/train"
    out = []
    for line in (directory / "exercises-benchmark-v6-repair-native-bare.jsonl").read_text().splitlines():
        row = json.loads(line)
        check, red = (row["real_verification"][key] for key in ("check", "start_check"))
        if check["valid"] is not True or red["valid"] or not red.get("diagnostics"):
            raise ValueError(f"{row['id']}: paired verdict requires real model-check contrast")
        label = next(name for name in CAUSES if row["id"].endswith(name))
        broken = row["expected"]["start_files"]
        fixed = {**broken, **json.loads(row["response"]["content"])["files"]}
        for verdict, files, captured, tested in (
            ("valid", fixed, check, row["real_verification"]["test"]),
            ("invalid", broken, red, None),
        ):
            answer = {"verdict": verdict}
            if verdict == "invalid":
                answer["root_cause"] = CAUSES[label]
            out.append(record(
                row["id"] + "-verdict-" + verdict, "native", "one-shot-verdict-protocol-bare",
                "Workspace profile: domain. Assess these saved files. Return a valid or invalid verdict. "
                "For invalid, give a specific source-level cause. Do not edit.\n\n" + workspace_text(files),
                answer, {"workspace_files": files},
                {"check": captured, "test": tested, "file_sha256": hashes(files)},
            ))
    (directory / "exercises-benchmark-v6-verdict-native-bare.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in out))
    print("verified native verdict pairs:", len(out) // 2)


if __name__ == "__main__":
    main()
