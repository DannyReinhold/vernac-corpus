"""Generate and independently verify the complete SHORT implementation fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from models import CASES

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
sys.path.insert(0, str(EVIDENCE / "gen4"))
from build import execute, hashes, record, ROOT
from templates import suite


def source_files(case):
    path = case.namespace.replace(".", "/")
    return {
        f"src/main/vernac/{path}/model.vernac": f"namespace {case.namespace};\n\n" + case.model,
        f"src/test/vernac/{path}/model_rules.vernac": suite(case.namespace, "ContractRules", case.scenarios),
    }


def fixture(case, cli):
    files = source_files(case)
    check = execute("check", cli, files)
    if not check.get("valid"):
        raise ValueError(f"{case.id}: {check}")
    tested = execute("test", cli, files)
    expected = {f"{case.namespace}.ContractRules.{name}": "PASSED" for name in case.scenarios}
    if tested.get("outcomes") != expected:
        raise ValueError(f"{case.id}: {tested}")
    main, tests = files
    prompt = (f"Workspace profile: domain.\nNamespace: {case.namespace}.\nTask: {case.task}\n\n"
              f"Provide exactly these files:\n- {main}\n- {tests}\n"
              f"The test suite must contain these scenario ids: {', '.join(case.scenarios)}.\n"
              'Respond with a single JSON object of the form {"files": {"<path>": "<content>"}}.')
    return record(
        case.id, case.family, "one-shot-eval-protocol-bare", prompt, {"files": files},
        {"solution": files[main], "scenarios": files[tests], "scenario_ids": list(case.scenarios)},
        {"scope": "model_and_scenarios", "check": check, "test": {"outcomes": expected}, "file_sha256": hashes(files)},
    )


def probe_args(case):
    if case.family == "service":
        return [str({"weighted": {0: 29}, "handling": {0: 35}, "excess": {2: 11, 3: 7},
                     "eligible": {3: 7, 5: 2}}[case.probe[0]][case.probe[1]])]
    return [",".join(map(str, value)) if isinstance(value, list) else str(value)
            for value in case.probe]


def capture(argv):
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    if proc.returncode:
        raise RuntimeError(f"{argv[-5:]}: {proc.stdout}\n{proc.stderr}")
    return proc.stdout


def runtime(cases, java, classpath, arguments=probe_args):
    with tempfile.TemporaryDirectory() as work:
        source, generated, classes = (Path(work) / name for name in ("sources", "generated", "classes"))
        for case in cases:
            main, *_ = source_files(case).items()
            name, content = main
            dest = source / name.removeprefix("src/main/vernac/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
        capture([java, "-cp", classpath, str(EVIDENCE / "behavior-contracts/Compile.java"),
                 str(source), str(generated)])
        classes.mkdir()
        capture([str(Path(java).with_name("javac")), "--release", "25", "-proc:none",
                 "-cp", classpath, "-d", str(classes), *map(str, sorted(generated.rglob("*.java"))),
                 str(EVIDENCE / "gen4/RuntimeChecks.java"), str(EVIDENCE / "gen6/PracticeChecks.java"),
                 str(HERE / "ImplementationChecks.java")])
        def verify(case):
            output = capture([java, "-cp", f"{classes}{os.pathsep}{classpath}", "ImplementationChecks",
                              case.id, case.namespace, case.family, *arguments(case)])
            prefix = f"PASS: {case.id}."
            lines = [line for line in output.splitlines() if line.startswith(prefix)]
            if not lines:
                raise ValueError(f"{case.id}: no independent checks executed")
            names = [line.removeprefix("PASS: ") for line in lines]
            digest = next(iter(hashes(source_files(case)).values()))
            return names, [f"MODEL: {case.id} {digest}", *lines]
        with ThreadPoolExecutor(max_workers=5) as pool:
            return dict(zip((case.id for case in cases), pool.map(verify, cases)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    parser.add_argument("--family", choices=sorted({case.family for case in CASES}))
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    cases = [case for case in CASES if args.family is None or case.family == args.family]
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda case: fixture(case, cli), cases))
    print(f"{len(rows)} workspaces passed check and {sum(len(c.scenarios) for c in cases)} scenarios", flush=True)
    results = runtime(cases, args.java, args.classpath)
    print(f"{sum(len(names) for names, _ in results.values())} independent runtime assertions passed")
    if args.family:
        return
    transcript = HERE / "runtime-results.txt"
    transcript.write_text("".join(line + "\n" for _, lines in results.values() for line in lines))
    for row in rows:
        row["expected"]["runtime_checks"] = results[row["id"]][0]
        row["real_verification"]["transcript"] = transcript.relative_to(ROOT).as_posix()
    for family in sorted({case.family for case in cases}):
        (ROOT / "data/train" / f"exercises-impl-{family}-bare.jsonl").write_text(
            "".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n"
                    for row in rows if row["family"] == family))


if __name__ == "__main__":
    main()
