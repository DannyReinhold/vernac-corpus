"""Attach successful generated-code checks to each exact new answer."""
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRANSCRIPT = HERE / "runtime-results.txt"


def main():
    checks = {}
    models = {}
    for line in TRANSCRIPT.read_text().splitlines():
        if match := re.fullmatch(r"PASS: (exercise-gen6-[\w-]+)\.([\w-]+)", line):
            checks.setdefault(match[1], []).append(match[0].removeprefix("PASS: "))
        if match := re.fullmatch(r"MODEL: (exercise-gen6-[\w-]+) ([a-f0-9]{64})", line):
            models[match[1]] = match[2]
    paths = sorted((ROOT / "data/train").glob("exercises-gen6-*-bare.jsonl"))
    batches = {path: [json.loads(line) for line in path.read_text().splitlines()] for path in paths}
    rows = [row for batch in batches.values() for row in batch]
    if not rows or {row["id"] for row in rows} != checks.keys():
        raise ValueError("Transcript must contain runtime evidence for every Gen 6 exercise")
    for row in rows:
        names = checks[row["id"]]
        [digest] = [value for path, value in row["real_verification"]["file_sha256"].items()
                    if path.startswith("src/main/")]
        if models.get(row["id"]) != digest:
            raise ValueError(f"{row['id']}: executed model hash mismatch")
        row["expected"]["runtime_checks"] = sorted(set(names))
        row["real_verification"]["transcript"] = TRANSCRIPT.relative_to(ROOT).as_posix()
    for path, batch in batches.items():
        path.write_text("".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n" for row in batch))


if __name__ == "__main__":
    main()
