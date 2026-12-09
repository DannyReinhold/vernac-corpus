"""Compile a candidate and run a pinned independent hard-skill behavior oracle."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[2] / "data/evidence"


def invoke(argv):
    res = subprocess.run(argv, capture_output=True, text=True, timeout=100)
    print(res.stdout, end="")
    print(res.stderr, end="", file=sys.stderr)
    return res


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True, choices=("entity", "rest", "service"))
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--java", default=os.environ.get("VERNAC_JAVA", "java"))
    parser.add_argument("--classpath", default=os.environ.get("VERNAC_TEST_CLASSPATH"))
    args = parser.parse_args()
    if not args.classpath:
        parser.error("set VERNAC_TEST_CLASSPATH for the isolated grader")
    [case] = [row for row in json.loads((HERE / "suite.json").read_text())["cases"]
              if row["behavior_gate"] == args.case]
    with tempfile.TemporaryDirectory(prefix="vernac-oracle-") as work:
        generated, classes = (Path(work) / name for name in ("generated", "classes"))
        build = invoke([args.java, "-cp", args.classpath, str(EVIDENCE / "behavior-contracts/Compile.java"),
                        str(args.workspace / "src/main/vernac"), str(generated)])
        if build.returncode:
            return 2
        oracle = [
            EVIDENCE / "gen4/RuntimeChecks.java",
            EVIDENCE / "gen6/PracticeChecks.java",
            EVIDENCE / "implementation/ImplementationChecks.java",
        ]
        classes.mkdir()
        javac = str(Path(args.java).with_name("javac"))
        compiled = invoke([javac, "--release", "25", "-proc:none", "-cp", args.classpath, "-d", str(classes),
                           *map(str, sorted(generated.rglob("*.java"))), *map(str, oracle)])
        if compiled.returncode:
            return 2
        result = invoke([args.java, "-cp", f"{classes}{os.pathsep}{args.classpath}",
                         "ImplementationChecks", *case["behavior_arguments"]])
        if result.returncode == 0:
            checks = [line for line in result.stdout.splitlines()
                      if line.startswith(f"PASS: {case['behavior_arguments'][0]}.")]
            return 0 if checks else 2
        if result.returncode == 1 and ("AssertionError" in result.stderr or "PortInvocationException" in result.stderr):
            return 1
        return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        sys.exit(2)
