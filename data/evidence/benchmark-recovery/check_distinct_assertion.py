"""Show that duplicate range assertions cannot detect missing string validation."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    folder = ROOT / "data/train"
    with (folder / "exercises-langcover-value-blank-string-range.jsonl").open() as source:
        r = next(row for row in map(json.loads, source) if row["id"] == "exercise-lc-vb-002")
    files = json.loads(r["response"]["content"])["files"]
    model = next(f for f in files if f.startswith("src/main/"))
    suite = next(f for f in files if f.startswith("src/test/"))
    good = execute("test", cli, files)["outcomes"]
    assert good and all(v == "PASSED" for v in good.values())
    mutant = dict(files)
    mutant[model] = mutant[model].replace(
        "require !(self string isBlank) else BlankLotStamp.", "require true else BlankLotStamp.")
    red = execute("test", cli, mutant)["outcomes"]
    assert next(v for k, v in red.items() if k.endswith(".rejectsBlankLotStamp")) == "FAILED", red
    mutant[suite] = mutant[suite].replace('expect LotStamp(" ") is invalid;', "expect MustLiters(9) is invalid;")
    duplicate = execute("test", cli, mutant)["outcomes"]
    assert duplicate and all(v == "PASSED" for v in duplicate.values()), duplicate
    print("PASS: missing blank validation fails its own assertion; duplicate range assertion masks the defect")


if __name__ == "__main__":
    main()
