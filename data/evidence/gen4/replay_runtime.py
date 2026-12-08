"""Compile the exact composition answers and exercise generated use-case wiring."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from templates import ROOT

HERE = Path(__file__).resolve().parent
CLASSPATH = os.environ.get("VERNAC_TEST_CLASSPATH")
JAVA = os.environ.get("VERNAC_JAVA", "java")


def run(*command):
    subprocess.run(command, check=True)


def main():
    with TemporaryDirectory() as work:
        source, generated, classes = (
            Path(work) / name for name in ("source", "generated", "classes")
        )
        samples = []
        path = ROOT / "data/train/exercises-gen4-composition-bare.jsonl"
        for record in map(json.loads, path.read_text().splitlines()):
            family = record["family"]
            if family not in {"collection", "query", "port", "rest"}:
                continue
            files = json.loads(record["response"]["content"])["files"]
            [(p, body)] = [
                (p, b) for p, b in files.items() if p.startswith("src/main/")
            ]
            target = source / p.removeprefix("src/main/vernac/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
            namespace = re.search(r"^namespace ([\w.]+);", body)[1]
            number = int(record["id"].rsplit("-", 1)[1])
            samples.append([family, record["id"], namespace, str(number + 1)])
        classes.mkdir()
        run(
            JAVA,
            "-cp",
            CLASSPATH,
            str(HERE.parent / "behavior-contracts/Compile.java"),
            str(source),
            str(generated),
        )
        run(
            str(Path(JAVA).with_name("javac")),
            "--release",
            "25",
            "-proc:none",
            "-cp",
            CLASSPATH,
            "-d",
            str(classes),
            str(HERE / "RuntimeChecks.java"),
            *(str(path) for path in sorted(generated.rglob("*.java"))),
        )
        for arguments in samples:
            run(
                JAVA,
                "-cp",
                f"{classes}{os.pathsep}{CLASSPATH}",
                "RuntimeChecks",
                *arguments,
            )


def attach_results(transcript):
    """Bind the generated-code check labels to the matching composition records."""
    path = ROOT / "data/train/exercises-gen4-composition-bare.jsonl"
    labels = [
        line.removeprefix("PASS: ")
        for line in transcript.read_text().splitlines()
        if line.startswith("PASS: ")
    ]
    rows = list(map(json.loads, path.read_text().splitlines()))
    checks_per_family = {"collection": 2, "query": 2, "port": 4, "rest": 6}
    for record in rows:
        count = checks_per_family.get(record["family"])
        if count is None:
            continue
        checks = [label for label in labels if label.startswith(record["id"] + ".")]
        if len(set(checks)) != count:
            raise ValueError(f'{record["id"]}: missing expected runtime checks')
        record["expected"]["runtime_checks"] = checks
        record["real_verification"]["transcript"] = transcript.relative_to(
            ROOT
        ).as_posix()
    path.write_text(
        "".join(
            json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n"
            for row in rows
        )
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--attach",
        type=Path,
        help="Attach a completed replay transcript from the corpus",
    )
    args = parser.parse_args()
    if args.attach:
        attach_results(args.attach.resolve())
    else:
        if not CLASSPATH:
            parser.error("set VERNAC_TEST_CLASSPATH")
        main()
