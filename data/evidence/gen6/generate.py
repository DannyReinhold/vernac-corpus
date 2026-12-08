"""Generate structurally distinct BARE implementation tasks and replay them."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gen4"))
from build import execute, hashes, record, ROOT
from templates import build, cases_from, suite

FAMILIES = ("query", "event", "entity", "service", "port", "rest", "authorization")


def variant(family, shape, number):
    seed = {"entity": "collection", "service": "collection"}.get(family, family)
    previous, model, tests, task, _ = build(seed, shape + number * 3)
    ns = f"practice{number}.{family}{shape}"
    model = model.replace(previous, ns)
    task = task.replace(previous, ns)
    cases = cases_from(tests)

    if family == "query":
        if shape == 0:
            finder = """    find DirectoryEntries paddedRange(ListingWeight minimum, ListingWeight? ceiling)
        where weight >= :minimum and weight < :ceiling when present order by weight asc, name asc;
"""
            extra = "Add paddedRange with inclusive required minimum and exclusive optional ceiling, ordering by weight then name ascending."
        elif shape == 1:
            finder = """    find DirectoryEntries activeAlias(String prefix)
        where alias is present and name starts with :prefix order by name desc;
"""
            extra = "Add activeAlias to filter entries with aliases by name prefix and order by name descending."
        else:
            finder = """    find DirectoryEntries outsideWindow(ListingWeight minimum, ListingWeight maximum)
        where not (weight >= :minimum and weight <= :maximum) order by weight desc;
"""
            extra = "Add outsideWindow to exclude the inclusive interval and order by weight descending."
        model = model.replace("repository DirectoryRepository for DirectoryEntry {",
                              "repository DirectoryRepository for DirectoryEntry {\n" + finder, 1)
        task += " " + extra
    elif family == "event":
        if shape == 0:
            model += """
value ReceiptText(String) validates {
    require !(self string isBlank) else BlankReceiptText.
};
recorded event ReceiptIssued(ReceiptText text);
port ReceiptBook {
    void append(ReceiptText text);
}
synchronous listener WriteReceipt on ReceiptIssued uses ReceiptBook book behavior {
    execute { book append: (event text). }
}
usecase IssueReceipt(ReceiptText text) returns ReceiptText behavior {
    execute java {
        self.emit(ReceiptIssued.create(text));
        return text;
    }
}
"""
            task += " Add independent IssueReceipt that records ReceiptIssued and returns the nonblank receipt text. A synchronous WriteReceipt listener appends the payload through ReceiptBook."
            cases["rejectsBlankReceipt"] = ['expect ReceiptText(" ") is invalid;']
        elif shape == 1:
            model = model.replace("self.emit(SpecimenTagged.create(parcelId, station));",
                                  """if (parcel.scanCount().total() == 1) {
            self.emit(SpecimenTagged.create(parcelId, station));
        }""")
            task += " Emit only when the post-update scan count is exactly one."
        else:
            model = model.replace("recorded event SpecimenTagged", "event SpecimenTagged")
            task = task.replace("emits recorded SpecimenTagged", "emits transient SpecimenTagged")
            if "\ndeferred listener" in model:
                model = model.split("\ndeferred listener")[0].rstrip() + "\n"
                task = task.split(" Also include a deferred")[0]
    elif family == "entity":
        if shape == 0:
            model = model.replace("} list Kits;", """    modify void unpack(SupplyId id) java {
        var line = self.components().by(id).orElseThrow();
        self.components(self.components().minusId(id));
        self.totalPieces(TotalPieces.of(self.totalPieces().pieces() - line.amount().pieces()));
    }
} list Kits;""")
            task += " Add unpack by supply id. Remove that entity and subtract its amount from the cached total."
        elif shape == 1:
            model = model.replace("} list Kits;", """    modify void clearKit() java {
        self.components(KitSupplies.empty());
        self.totalPieces(TotalPieces.of(0));
    }
} list Kits;""")
            cases["clearsNonemptyKit"] = [*cases["accumulatesTotals"][:2],
                                         "when assembly.clearKit();", "expect (assembly totalPieces pieces == 0);"]
            task += " Add clearKit, resetting both collection and cached total, and test it after installing a supply."
        else:
            model = model.replace("} list Kits;", """    read int supplyCount() java {
        return self.components().size();
    }
} list Kits;""")
            task += " Expose a read behavior supplyCount returning the number of entities, separately from the total amount."
    elif family == "service":
        if shape == 0:
            original = "total += component.amount().pieces();"
            changed = "total = Math.max(total, component.amount().pieces());"
            model = model.replace(original, changed).replace("int sum(", "int peak(").replace(".sum(assembly)", ".peak(assembly)")
            task = task.replace("KitMath.sum recomputes the sum", "KitMath.peak computes the largest individual amount, defaulting to zero,").replace("total recomputed by KitMath", "the largest individual amount from KitMath")
        elif shape == 1:
            model = model.replace("return total;", "return total / Math.max(1, assembly.components().size());").replace("int sum(", "int average(").replace(".sum(assembly)", ".average(assembly)")
            task = task.replace("KitMath.sum recomputes the sum", "KitMath.average computes the integer average (zero when empty)").replace("total recomputed by KitMath", "the integer average from KitMath")
        else:
            model = model.replace("total += component.amount().pieces();", "if (component.amount().pieces() >= 3) total++;").replace("int sum(", "int bulkCount(").replace(".sum(assembly)", ".bulkCount(assembly)")
            task = task.replace("KitMath.sum recomputes the sum", "KitMath.bulkCount counts supplies of at least three pieces").replace("total recomputed by KitMath", "the bulk supply count from KitMath")
    elif family == "port":
        if shape == 0:
            model = model.replace("int offsetTenths from", f'int scale from "{ns}.scale";\n        int offsetTenths from')
            model = model.replace("reading + self.offsetTenths()", "reading * self.scale() + self.offsetTenths()")
            task += f" Add integer configuration {ns}.scale and apply the scale to the raw reading before adding the offset."
        elif shape == 1:
            model = model.replace("return Reading.of(reading + self.offsetTenths());",
                                  "return Reading.of(Math.max(-999, reading + self.offsetTenths()));")
            task += " Clamp the calibrated reading to at least -999 so a negative offset cannot violate its lower bound."
        else:
            model += """
port ReadingReview {
    Reading evaluate(Reading reading);
}
adapter IdentityReview implements ReadingReview {
    behavior {
        public Reading evaluate(Reading reading) { return reading. }
    }
}
usecase ReviewReading(Reading reading) returns Reading uses ReadingReview review behavior {
    execute vernac { return review evaluate: reading. }
}
"""
            task += " Add a second port ReadingReview with evaluate, a native identity adapter, and ReviewReading delegating to that port."
    elif family == "rest":
        if shape == 0:
            model = model.replace("schema Payload(String shelfMark);",
                                  "schema Payload(String shelfMark, String sourceName);")
            task += " Require a sourceName string in the transport payload but keep only the shelfMark in LocationTag."
        elif shape == 1:
            model = model.replace("response Problem;", 'response Problem;\n                when status = 410 then fail remote UNEXPECTED_STATUS "Entry removed";', 1)
            task += " Classify 410 as remote UNEXPECTED_STATUS, separately from absent 404."
        else:
            model = model.replace('when status = 401', 'when status = 403')
            task = task.replace("401 as local", "403 as local")
            model += """
usecase PurgeCatalog() uses CatalogGateway catalog behavior {
    execute java { self.catalog().purge(); }
}
"""
            task += " Add PurgeCatalog delegating the DELETE operation through CatalogGateway."
    else:
        if shape == 0:
            model += """
usecase ViewReview(ReviewId id) returns ReviewCode
requires all { permission ReviewPermissions.VIEW on id; }
uses ReviewRepository items
behavior {
    execute java { return self.items().byId(id).code(); }
}
"""
            task += " Add ViewReview returning the item's code through the repository, requiring only VIEW on its id."
        elif shape == 1:
            model += f"""
permission ArchivePermissions {{
    ARCHIVE;
}}
role {ns}.ArchiveOperator {{
    permission ReviewPermissions.VIEW;
    permission ArchivePermissions.ARCHIVE;
}}
usecase ArchiveReview(ReviewId id) returns ReviewId
requires all {{
    permission ReviewPermissions.VIEW on id;
    permission ArchivePermissions.ARCHIVE on id;
}}
behavior {{ execute {{ return id. }} }}
"""
            task += " Add ArchivePermissions with ARCHIVE and ArchiveOperator granted VIEW and ARCHIVE. ArchiveReview requires both on its resource and returns its id."
        else:
            model += """
usecase InspectReview(ReviewId id) returns ReviewCode
requires any {
    permission ReviewPermissions.VIEW on id;
    permission ReviewPermissions.EXPORT on id;
}
uses ReviewRepository items
behavior { execute java { return self.items().byId(id).code(); } }
"""
            task += " Add InspectReview to load and return the code, accepting either VIEW or EXPORT on that item id."
    return ns, model, suite(ns, "PracticeRules", cases), task, list(cases)


def fixture(family, shape, number, cli):
    ns, model, tests, task, names = variant(family, shape, number)
    folder = ns.replace(".", "/")
    main = f"src/main/vernac/{folder}/model.vernac"
    test = f"src/test/vernac/{folder}/model_rules.vernac"
    files = {main: model, test: tests}
    check = execute("check", cli, files)
    if not check.get("valid"):
        raise ValueError([d["message"] for d in check.get("diagnostics", [])][:2])
    outcome = execute("test", cli, files)
    expected = {f"{ns}.PracticeRules.{name}": "PASSED" for name in names}
    if outcome.get("outcomes") != expected:
        raise ValueError(str(outcome)[:1000])
    row = record(
        f"exercise-gen6-{family}-{shape}-{number}", family, "one-shot-eval-protocol-bare",
        f"Workspace profile: domain.\nNamespace: {ns}.\nTask: {task}\n\n"
        f"Provide exactly these files:\n- {main}\n- {test}\n"
        f"The test suite must contain these scenario ids: {', '.join(names)}.",
        {"files": files}, {"solution": model, "scenarios": tests, "scenario_ids": names},
        {"scope": "model_and_scenarios", "check": check, "test": {"outcomes": expected}, "file_sha256": hashes(files)},
    )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    parser.add_argument("--classpath", required=True)
    parser.add_argument("--variants", type=int, default=2, choices=(1, 2))
    args = parser.parse_args()
    cli = [args.java, "-cp", args.classpath, "org.vernac.compiler.pipeline.ScenarioCli"]
    workload = [(family, shape, n) for family in FAMILIES for shape in range(3) for n in range(args.variants)]
    rows, failures = [], []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {work: pool.submit(fixture, *work, cli) for work in workload}
        for work, future in futures.items():
            try:
                rows.append(future.result())
            except Exception as exc:
                failures.append(work)
                print(work, exc, flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} verification failures")
    folder = ROOT / "data/train"
    for family in FAMILIES:
        (folder / f"exercises-gen6-{family}-bare.jsonl").write_text(
            "".join(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n"
                    for row in rows if row["family"] == family))
    print(len(rows), "implementation tasks and", sum(len(row["expected"]["scenario_ids"]) for row in rows), "scenarios")


if __name__ == "__main__":
    main()
