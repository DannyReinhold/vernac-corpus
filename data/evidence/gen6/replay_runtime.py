"""Execute generated Vernac code for every new workspace."""
import argparse
import hashlib
from pathlib import Path
import os
import subprocess
from tempfile import TemporaryDirectory

from generate import FAMILIES, ROOT, variant

HERE = Path(__file__).resolve().parent


def run(argv):
    subprocess.run(argv, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", type=int, default=2, choices=(1, 2))
    parser.add_argument("--family", choices=FAMILIES)
    args = parser.parse_args()
    classpath = os.environ["VERNAC_TEST_CLASSPATH"]
    os.environ["VERNAC_TEST_JDBC_URL"]
    java = os.environ.get("VERNAC_JAVA", "java")
    with TemporaryDirectory() as work:
        root = Path(work)
        combined, generated, classes = (root / name for name in ("sources", "generated", "classes"))
        cases = []
        for family in ((args.family,) if args.family else FAMILIES):
            for shape in range(3):
                for number in range(args.variants):
                    ns, model, _, _, _ = variant(family, shape, number)
                    sid = f"exercise-gen6-{family}-{shape}-{number}"
                    source = root / sid / "sources"
                    for folder in (combined, source):
                        file = folder / ns.replace(".", "/") / "model.vernac"
                        file.parent.mkdir(parents=True, exist_ok=True)
                        file.write_text(model)
                    cases.append(([sid, ns, str(shape), str(number), family, str(source)], hashlib.sha256(model.encode()).hexdigest()))
        classes.mkdir()
        run([java, "-cp", classpath, str(HERE.parent / "behavior-contracts/Compile.java"),
             str(combined), str(generated)])
        javac = str(Path(java).with_name("javac"))
        run([javac, "--release", "25", "-proc:none", "-cp", classpath, "-d", str(classes),
             *map(str, generated.rglob("*.java")), str(HERE.parent / "gen4/RuntimeChecks.java"),
             str(HERE / "PracticeChecks.java")])
        failures = []
        for case, digest in cases:
            try:
                run([java, "-cp", f"{classes}{os.pathsep}{classpath}", "PracticeChecks", *case])
            except subprocess.CalledProcessError:
                failures.append(case[0])
            else:
                print(f"MODEL: {case[0]} {digest}", flush=True)
        if failures:
            raise SystemExit("Failed replay: " + ", ".join(failures))


if __name__ == "__main__":
    main()
