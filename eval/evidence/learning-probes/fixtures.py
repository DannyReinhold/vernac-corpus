"""Generate the three public composition probes from versioned Vernac templates."""
from dataclasses import replace
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVIDENCE = ROOT / "data/evidence"
sys.path.insert(0, str(EVIDENCE / "transfer-v5"))
from contracts import placement, remote
sys.path.insert(0, str(EVIDENCE / "implementation"))
from models import service


def make(case, scaffold_at, missing, alternative, wrong):
    ns = case.namespace
    header = f"namespace {ns};\n\n"
    folder = ns.replace(".", "/")
    main = f"src/main/vernac/{folder}/model.vernac"
    fixed = f"src/main/vernac/{folder}/support.vernac"
    checks = f"src/test/vernac/{folder}/independent.vernac"
    suite = header + "suite Independent {\n"
    for name, lines in case.scenarios.items():
        suite += f"    scenario {name} {{\n" + "".join(f"        {line}\n" for line in lines) + "    }\n"
    suite += "}\n"
    if any(case.model.count(text) != 1 for text in (scaffold_at, missing, wrong[0], alternative[0])):
        raise ValueError(f"{case.id}: probe template anchors are not unique")
    offset = case.model.index(scaffold_at)
    model = header + case.model
    scaffold = {fixed: header + case.model[:offset]}
    prompt = f"Use namespace {ns}. {case.task}"
    return {
        "id": case.domain,
        "family": case.family,
        "checks": {checks: suite},
        "scenario_ids": [f"{ns}.Independent.{name}" for name in case.scenarios],
        "behavior_gate": case.family,
        "behavior_arguments": [case.id, ns, case.family, *map(str, case.probe)],
        "references": [{main: model}, {main: model.replace(*alternative, 1)}],
        "mutants": [{main: model.replace(*wrong, 1)}],
        "levels": {
            "bounded": {"prompt": prompt + " Complete the marked behavior in the supplied model.",
                        "start": {main: model.replace(missing, "// TODO: implement this behavior", 1)},
                        "editable": [main], "reference": {main: model}},
            "scaffold": {"prompt": prompt + " Create the missing declarations in model.vernac. Keep support.vernac.",
                         "start": scaffold, "editable": [main],
                         "reference": {main: header + case.model[offset:]}},
            "free": {"prompt": prompt + " Create the complete model in model.vernac.",
                     "start": {}, "editable": [main], "reference": {main: model}},
        },
    }


def fixtures():
    collection = placement("printroomcalibration", "remove", 7)
    body = """if (plan.placements().by(placementId).isEmpty()) throw new IllegalStateException("PlacementNotFound");
        plan.remove(placementId);
        self.plans().save(plan);
        return Result.of(placementId, plan.used());"""
    yield make(collection, "repository PlanRepository for Plan", body,
               ("return Result.of(placementId, plan.used());",
                "var remaining = plan.used();\n        return Result.of(placementId, remaining);"),
               ("plan.remove(placementId);", "// Incorrect: the removal is omitted."))
    rest = remote("ceramicdispatchcalibration", "attempts", "BLOCKED", 422, 429, "RATE_LIMITED", False)
    rest = replace(rest, model=rest.model.replace("response.attempts >= 3", "response.attempts >= 4"),
                   task=rest.task.replace("at least three", "at least four"),
                   probe=(*rest.probe[:-1], 4))
    branch = 'when status = 429 and response.attempts >= 4\n                then fail remote RATE_LIMITED "Stock lookup failed";'
    yield make(rest, "adapter StockHttp implements StockLookup", branch,
               ('then fail remote RATE_LIMITED "Stock lookup failed";',
                'then fail remote RATE_LIMITED "The retry allowance is exhausted";'),
               ("response.attempts >= 4", "response.attempts >= 3"))
    rating = service("binderweightcalibration", "weighted", 0)
    original = "total += item.quantity().units() * item.weight().units();"
    expected = "total += Math.min(item.quantity().units(), 3) * item.weight().units();"
    rating = replace(rating, model=rating.model.replace(original, expected),
                     task=rating.task.replace("sum quantity multiplied by weight over each parcel",
                                              "sum each parcel's quantity capped at three and multiplied by its weight"),
                     probe=(22,))
    yield make(rating, "service BatchRating behavior", expected,
               (expected, "int capped = Math.min(item.quantity().units(), 3);\n            total += capped * item.weight().units();"),
               (expected, original))


if __name__ == "__main__":
    path = HERE / "suite.json"
    path.write_text(json.dumps({"id": "public-hard-skills-diagnostic-v1", "visibility": "public-calibration",
                                "cases": list(fixtures())}, indent=2) + "\n")
