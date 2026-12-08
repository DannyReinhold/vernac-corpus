"""Build the two BARE exercises from the PostgreSQL-replayed fixtures."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "gen4"))
from build import execute, hashes, record, ROOT

TASKS = {
    "dispatch": (
        "workshop.dispatch",
        """Model dispatches with a nonblank DispatchCode, a positive Priority, optional tracking code,
and phase READY or SENT. release transitions READY to SENT and rejects a repeat with AlreadySent.
List Dispatches. In DispatchRepository, untrackedAtLeast includes its minimum, filters out rows
with tracking, and orders by priority descending then code ascending. byCode returns an optional
single dispatch. Define the DispatchRelease term, VIEW and RELEASE permissions and a
DispatchOperator granted both. The ReleaseDispatch use case requires both permissions on the
target dispatch id, loads the dispatch, releases and saves it, then records DispatchReleased
with its id and code. Its synchronous listener forwards the code to ReleaseJournal.note.
Write scenarios releasesReadyDispatch and rejectsDuplicateRelease. The integration checks
use a seeded repository, resource-scoped authorization and the generated event store.""",
        ["query-order-boundary-and-absence", "optional-single-result", "authorization-denies-before-mutation",
         "authorized-mutation-commits", "event-stored-and-delivered"],
    ),
    "reservations": (
        "fabric.reservations",
        """Model reservations with a nonblank label, positive BookingMinutes and mutable BOOKED or
RELEASED state. Cancel only a booked reservation and reject a repeat with AlreadyReleased.
List Reservations. In ReservationRepository, within takes a state, an inclusive minimum,
and an optional exclusive maximum. Filter by state, guard the optional bound and sort
by duration then label ascending. CancelReservation loads and cancels one reservation
by id, saves it and returns its id. Write scenarios cancelsOneBooking and
rejectsDuplicateCancellation. The PostgreSQL checks compare results with and without the
upper bound and verify that cancellation removes the record from the booked query.""",
        ["exclusive-upper-inclusive-lower", "absent-upper-and-state-filter", "cancellation-changes-query-result"],
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    transcript = HERE / "postgres-result.txt"
    passed = {line.removeprefix("PASS: ") for line in transcript.read_text().splitlines() if line.startswith("PASS: ")}
    rows = []
    for key, (namespace, task, checks) in TASKS.items():
        labels = [f"{key}.{check}" for check in checks]
        assert set(labels) <= passed, labels
        folder = namespace.replace(".", "/")
        main, test = f"src/main/vernac/{folder}/model.vernac", f"src/test/vernac/{folder}/model_rules.vernac"
        files = {path: (HERE / path).read_text() for path in (main, test)}
        check = execute("check", cli, files)
        tested = execute("test", cli, files)
        names = re.findall(r"\bscenario (\w+)", files[test])
        outcomes = tested["outcomes"]
        assert check["valid"] and {n.rsplit(".", 1)[-1] for n in outcomes} == set(names)
        assert all(result == "PASSED" for result in outcomes.values()), tested
        rows.append(record(
            f"exercise-gen5-integration-{key}", key, "one-shot-eval-protocol-bare",
            f"Workspace profile: domain.\nNamespace: {namespace}.\n{task}\n\n"
            f"Provide exactly these files:\n- {main}\n- {test}\n",
            {"files": files},
            {"solution": files[main], "scenarios": files[test], "scenario_ids": names, "runtime_checks": labels},
            {"scope": "model_and_scenarios", "file_sha256": hashes(files), "check": check,
             "test": {"outcomes": outcomes}, "transcript": transcript.relative_to(ROOT).as_posix()},
        ))
    (ROOT / "data/train/exercises-gen5-integration-bare.jsonl").write_text(
        "".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n" for row in rows)
    )


if __name__ == "__main__":
    main()
