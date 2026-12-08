"""Prove the Gen 6 runtime assertions reject selected near-miss implementations."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from generate import variant

HERE = Path(__file__).resolve().parent

MUTATIONS = [
    ("query", 0, "weight < :ceiling", "weight <= :ceiling", "exclusive-ceiling"),
    ("event", 0, "self.emit(ReceiptIssued.create(text));", "", "receipt-through-listener"),
    ("authorization", 1, "requires all {\n    permission ReviewPermissions.VIEW on id;\n    permission ArchivePermissions.ARCHIVE on id;",
     "requires any {\n    permission ReviewPermissions.VIEW on id;\n    permission ArchivePermissions.ARCHIVE on id;", "Unexpected permission grant"),
]


def main():
    cp = os.environ["VERNAC_TEST_CLASSPATH"]
    os.environ["VERNAC_TEST_JDBC_URL"]
    java = os.environ.get("VERNAC_JAVA", "java")
    with TemporaryDirectory() as work:
        root = Path(work)
        combined, generated, classes = (root / name for name in ("sources", "generated", "classes"))
        cases = []
        for family, shape, original, mutated, assertion in MUTATIONS:
            ns, model, _, _, _ = variant(family, shape, 0)
            if model.count(original) != 1:
                raise ValueError(f"{family}: expected one mutation")
            source = root / family
            for folder in (combined, source):
                path = folder / ns.replace(".", "/") / "model.vernac"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(model.replace(original, mutated))
            cases.append((family, shape, ns, source, assertion))
        classes.mkdir()
        subprocess.run([java, "-cp", cp, str(HERE.parent / "behavior-contracts/Compile.java"),
                        str(combined), str(generated)], check=True)
        subprocess.run([str(Path(java).with_name("javac")), "--release", "25", "-proc:none",
                        "-cp", cp, "-d", str(classes), *map(str, generated.rglob("*.java")),
                        str(HERE.parent / "gen4/RuntimeChecks.java"), str(HERE / "PracticeChecks.java")], check=True)
        for family, shape, ns, source, assertion in cases:
            result = subprocess.run([java, "-cp", f"{classes}{os.pathsep}{cp}", "PracticeChecks",
                                     "mutation", ns, str(shape), "0", family, str(source)],
                                    capture_output=True, text=True)
            if result.returncode == 0 or f"java.lang.AssertionError: {'' if family == 'authorization' else 'mutation.'}{assertion}" not in result.stderr:
                raise ValueError(f"{family}: wrong failure or undetected mutation\n{result.stdout}{result.stderr}")
            print(f"PASS: {family} mutant rejected by {assertion}")


if __name__ == "__main__":
    main()
