"""Transfer tasks in domains independent of the frozen acceptance suite."""
from dataclasses import replace
from pathlib import Path
import sys

EVIDENCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EVIDENCE / "hard-skills-v4"))
from cases import access, entity, http
from models import event


def placement(domain, operation, limit):
    case = entity(domain, "capacity", limit)
    title, args, result, body, contract = {
        "read": ("LocatePlacement", "PlanId planId, PlacementId placementId", "Quantity",
                 """var selected = plan.placements().by(placementId)
            .orElseThrow(() -> new IllegalStateException("PlacementNotFound"));
        return selected.amount();""",
                 "LocatePlacement loads the plan and returns the quantity of the identified placement without saving."),
        "remove": ("Unplace", "PlanId planId, PlacementId placementId", "(PlacementId removedId, Used remaining)",
                   """if (plan.placements().by(placementId).isEmpty()) throw new IllegalStateException("PlacementNotFound");
        plan.remove(placementId);
        self.plans().save(plan);
        return Result.of(placementId, plan.used());""",
                   "Unplace removes the specified placement, saves once, and returns its ID and remaining total."),
        "book": ("BookPlacement", "PlanId planId, PlacementCode code, Quantity quantity",
                 "(PlacementId bookedId, Used total)",
                 """var added = Placement.create(code, quantity);
        plan.place(added);
        self.plans().save(plan);
        return Result.of(added.id(), plan.used());""",
                 "BookPlacement creates and adds a placement, saves once on success, and returns the new ID and total. "
                 "Capacity failure must leave the plan unchanged."),
    }[operation]
    model = case.model + f'''
repository PlanRepository for Plan {{}}

usecase {title}({args}) returns {result} uses PlanRepository plans behavior {{
    execute java {{
        var plan = self.plans().byId(planId);
        {body}
    }}
}};
'''
    if operation != "book":
        contract += ' Reject an unknown placement ID with PlacementNotFound.'
    return replace(case, model=model, task=case.task + " " + contract + " Use the PlanRepository binding plans.",
                   probe=("flow", operation, limit))


def readings(domain, mode, start, step, threshold=None):
    trigger = "transient" if mode == "all" else ("threshold" if mode == "milestone" else "even")
    case = event(domain, trigger, threshold if threshold is not None else start)
    if mode == "all":
        condition, report = "", "on each successful registration"
        emitted = [1, 2, 3]
    elif mode == "milestone":
        condition, report = f"if (tracker.readings().units() == {threshold}) ", f"when the new count reaches exactly {threshold}"
        emitted = [i for i in range(1, 4) if start + i * step == threshold]
    else:
        condition, report = "if (tracker.readings().units() % 3 == 0) ", "when the new count is divisible by three"
        emitted = [i for i in range(1, 4) if (start + i * step) % 3 == 0]
    old = next(line for line in case.model.splitlines() if "self.emit(" in line)
    model = case.model.replace(old, "        " + condition + "self.emit" + old.split("self.emit", 1)[1])
    model = model.replace("units() + 1", f"units() + {step}")
    task = (f"Tracker register increases its nonnegative ReadingCount by {step}. RegisterReading loads, updates and saves. "
            f"Emit a {'transient' if mode == 'all' else 'recorded'} ReadingRegistered event {report}, "
            "with the tracker ID and post-update count. Synchronous WriteReading passes both to ReadingJournal.append. "
            "The use case returns the updated count, including when there was no emission.")
    cases = {"incrementsCount": [f"given tracker = Tracker(ReadingCount({start}));",
                                  "when tracker.register();", f"expect (tracker readings units == {start + step});"],
             "rejectsNegativeCount": ["expect ReadingCount(-1) is invalid;"]}
    return replace(case, model=model, task=task, scenarios=cases, probe=(mode != "all", start, emitted, step))


def remote(domain, shape, code, denied, status, category, local):
    case = http(domain, denied, code, status, category, local, shape)
    if shape != "absent":
        return case
    model = (case.model.replace('response.code = "' + code + '"', 'response.meta.code is absent')
             .replace("schema Problem(String? code);", "schema Problem(Meta? meta);\n    schema Meta(String? code);"))
    task = case.task.replace(f"JSON code equal to {code}", "a missing nested JSON meta.code")
    # Keep the existing probe argument format and append the reversed predicate marker.
    return replace(case, model=model, task=task, probe=(*case.probe[:-1], True, 0, "absent"))


CASES = (
    *(placement(domain, action, cap) for domain, action, cap in (
        ("loomslots", "read", 4), ("glazetrays", "read", 3), ("surveysections", "read", 5),
        ("paperbundles", "remove", 4), ("sensorinventory", "remove", 3), ("seedbeds", "remove", 6),
        ("printqueues", "remove", 5), ("sketchpanels", "book", 3), ("inkcarriers", "book", 4),
        ("jigbooking", "book", 2))),
    *(readings(domain, mode, start, step, target) for domain, mode, start, step, target in (
        ("pressstrokes", "milestone", 1, 2, 5), ("stitchcycles", "milestone", 0, 3, 6),
        ("panelpulses", "milestone", 2, 1, 4), ("cutpasses", "milestone", 3, 4, 11),
        ("airgrids", "divisible", 1, 2, None), ("glasspulses", "divisible", 2, 2, None),
        ("pumpcycles", "divisible", 1, 1, None), ("threadscans", "all", 4, 1, None),
        ("rackscans", "all", 0, 2, None), ("harvestcounts", "all", 2, 3, None))),
    remote("chalksupply", "nested", "HELD", 409, 403, "AUTHENTICATION", True),
    remote("pulpledger", "nested", "RETIRED", 422, 410, "UNEXPECTED_STATUS", False),
    remote("needlecatalog", "attempts", "BLOCKED", 409, 429, "RATE_LIMITED", False),
    remote("hingeinventory", "attempts", "SEALED", 422, 429, "RATE_LIMITED", False),
    remote("grainregistry", "flat", "EXPIRED", 422, 401, "AUTHENTICATION", True),
    remote("patternalmanac", "flat", "ON_HOLD", 409, 503, "UNEXPECTED_STATUS", False),
    remote("boardlocator", "absent", "UNUSED", 409, 403, "AUTHENTICATION", True),
    remote("varnishstock", "absent", "UNUSED", 422, 410, "UNEXPECTED_STATUS", False),
    remote("wireoutlet", "nested", "SUSPENDED", 409, 401, "AUTHENTICATION", True),
    remote("threadindex", "attempts", "LOCKED", 422, 429, "RATE_LIMITED", False),
    access("tagapproval", "all", "release", "tagRecords"),
    access("soundreleases", "all", "inspect", "recordings"),
    access("kilnapprovals", "any", "release", "releaseLog"),
    access("gaugevault", "any", "inspect", "instruments"),
    access("spoolcatalog", "read", "inspect", "spools"),
    access("proofdispatch", "read", "release", "proofs"),
)
