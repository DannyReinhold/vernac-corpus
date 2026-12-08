"""Compile the exact exported DTO and HTTP answers and run generated-code checks."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

DIRECTORY = Path(__file__).resolve().parent
TRAIN = DIRECTORY.parent.parent / "train"
CLASSPATH = os.environ["VERNAC_TEST_CLASSPATH"]


def run(*command):
    subprocess.run(command, check=True)


def fixtures(source_root):
    for family, kind in (("dto-patch-mapping", "patch"), ("http-inbound-adapter", "http")):
        path = TRAIN / f"exercises-langcover-{family}.jsonl"
        for record in map(json.loads, path.read_text().splitlines()):
            files = json.loads(record["response"]["content"])["files"]
            [(path, source)] = files.items()
            destination = source_root / path.removeprefix("src/main/vernac/")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(source)
            namespace = re.search(r"^namespace ([\w.]+);", source)[1]
            adapter = re.search(r"^adapter (\w+) ", source, re.M)[1]
            args = [kind, record["id"], namespace, adapter]
            if kind == "http":
                args.extend([
                    re.search(r'base "([^"]+)"', source)[1],
                    re.search(r"^usecase (\w+)\(", source, re.M)[1],
                    re.search(r"schema \w+Request\(String (\w+)\);", source)[1],
                ])
            yield args


def main():
    with TemporaryDirectory() as work:
        source, generated, classes = (Path(work) / name for name in ("source", "generated", "classes"))
        samples = list(fixtures(source))
        classes.mkdir()
        run("java", "-cp", CLASSPATH, str(DIRECTORY / "Compile.java"), str(source), str(generated))
        run("javac", "--release", "25", "-proc:none", "-cp", CLASSPATH, "-d", str(classes),
            str(DIRECTORY / "ReplayLangcover.java"), *(str(path) for path in generated.rglob("*.java")))
        for arguments in samples:
            run("java", "-cp", f"{classes}{os.pathsep}{CLASSPATH}", "ReplayLangcover", *arguments)


if __name__ == "__main__":
    main()
