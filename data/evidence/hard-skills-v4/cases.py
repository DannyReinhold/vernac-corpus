"""Contracts for the 4B implementation curriculum and retention set."""
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "implementation"))
from models import Case, collections, roles, rest, service


def entity(domain, shape, limit, cap=None):
    case = collections(domain, shape, limit)
    if cap is None:
        return case
    marker = "    modify void place(Placement placement) java {\n"
    extra = f'''        if (placement.amount().units() > {cap})
            throw new IllegalStateException("PlacementTooLarge");
'''
    return replace(case, model=case.model.replace(marker, marker + extra, 1),
                   task=case.task + f" Reject individual placements above {cap} with PlacementTooLarge.",
                   probe=(*case.probe, cap))


def rating(domain, operation, threshold, expected, base):
    case = service(domain, base, 0)
    original = "total += item.quantity().units() * item.weight().units();"
    return replace(case, model=case.model.replace(original, operation).replace("batches", "ledger"),
                   task=("Model Batch and Parcel, each parcel with positive Quantity and Weight. "
                         "Batch.append stores an entity in its declared collection. BatchRating.rate gives zero for empty batches and "
                         + threshold + ". RateBatch loads by ID from its BatchRepository binding ledger, delegates to BatchRating and does not save."),
                   probe=(expected,))


def access(domain, mode, action, binding):
    case = roles(domain, mode, action)
    return replace(case, model=case.model.replace("WorkRepository items", f"WorkRepository {binding}")
                   .replace("self.items()", f"self.{binding}()"),
                   task=case.task + f" Name the repository binding {binding}; pass the requested WorkId to it.")


def http(domain, denied, reason, status, category, local, condition):
    case = rest(domain, denied, reason, status, category, local)
    if condition == "nested":
        model = (case.model.replace("response.code", "response.meta.code")
                 .replace("schema Problem(String? code);", "schema Problem(Meta? meta);\n    schema Meta(String? code);"))
        task = case.task.replace("JSON code", "JSON meta.code")
        return replace(case, model=model, task=task, probe=(*case.probe[:-1], True))
    if condition == "attempts":
        model = (case.model.replace(f"when status = {status}\n", f"when status = {status} and response.attempts >= 3\n")
                 .replace("schema Problem(String? code);", "schema Problem(String? code, int? attempts);"))
        task = case.task.replace(f"HTTP {status} fails", f"HTTP {status} with at least three reported attempts fails")
        return replace(case, model=model, task=task, probe=(*case.probe, 3))
    return case


def invariant(domain, lower, upper, exact):
    compare = "==" if exact else "<="
    contract = "equal the limit" if exact else "stay at or below the limit"
    positive = lower + 2
    rejected = positive + 1
    model = f'''id TrialId;
value Load(int units) validates {{
    require (self units >= {lower}) else BelowRange.
    require (self units <= {upper}) else AboveRange.
}};
aggregate Trial[TrialId](Load limit, mut Load accepted) behavior {{
    modify void accept(Load demand) vernac {{
        require (demand units) {compare} (self limit units) else OutsideLimit.
        self accepted = demand.
    }}
}} list Trials;
'''
    cases = {
        "acceptsAtLimit": [f"given trial = Trial(Load({positive}), Load({lower}));",
                           f"when trial.accept(Load({positive}));", f"expect (trial accepted units == {positive});"],
        "rejectKeepsOldLoad": [f"given trial = Trial(Load({positive}), Load({lower}));",
                               f"when trial.accept(Load({rejected})) rejects OutsideLimit;",
                               f"expect (trial accepted units == {lower});"],
        "rejectsBelowRange": [f"expect Load({lower-1}) is invalid;"],
        "rejectsAboveRange": [f"expect Load({upper+1}) is invalid;"],
    }
    if exact:
        cases["rejectsBelowLimitToo"] = [f"given trial = Trial(Load({positive}), Load({lower}));",
                                       f"when trial.accept(Load({lower+1})) rejects OutsideLimit;",
                                       f"expect (trial accepted units == {lower});"]
    return Case("invariant", domain, model, f"Model Load inclusive {lower} through {upper}, with BelowRange and "
                "AboveRange. Trial stores an immutable limit and mutable accepted load. Its accept method must "
                f"{contract} or reject with OutsideLimit without changing the prior value. "
                "Include separate checks for construction and state before and after acceptance.", cases, (lower, upper, exact))


CASES = (
    entity("crateallocation", "capacity", 4, 9), entity("kilnrepacking", "capacity", 3, 10),
    entity("spoolbudget", "budget", 11, 12), entity("ceramicbatch", "budget", 13, 14),
    entity("instrumentcheckin", "unique", 0, 9), entity("paneldispatch", "unique", 0, 14),
    entity("rackbundles", "capacity", 5), entity("grainlots", "budget", 17),
    rating("samplecredits", "total += Math.min(item.quantity().units(), 3);", "sums capped quantities, at most three units per parcel", 8, "weighted"),
    rating("dispatchpoints", "total += Math.max(item.quantity().units(), item.weight().units());", "sums the larger of quantity and weight for each parcel", 14, "weighted"),
    rating("dryingcapacity", "total += (item.quantity().units() + item.weight().units() - 1) / item.weight().units();", "sums the ceilings of quantity divided by weight", 7, "weighted"),
    rating("opticssurcharge", "total += item.quantity().units() * item.weight().units() + (item.weight().units() > 2 ? 3 : 0);", "sums weighted quantity with three extra points for every parcel heavier than two", 35, "weighted"),
    rating("loomweights", "if (item.quantity().units() != 4) total += item.weight().units();", "sums weights except for parcels of quantity four", 8, "weighted"),
    rating("gradedloads", "total = Math.max(total, item.quantity().units() * item.weight().units());", "takes the maximum weighted parcel quantity", 15, "weighted"),
    rating("bulkpowder", "if (item.quantity().units() >= 4) total += item.weight().units();", "sums weights only for quantities at least four", 4, "weighted"),
    rating("strandpacking", "total += item.quantity().units() % item.weight().units();", "sums the division remainders of quantity by weight", 4, "weighted"),
    access("patternvault", "read", "inspect", "archive"),
    access("instrumentaudit", "all", "release", "register"),
    access("specimendesk", "any", "inspect", "catalog"),
    access("retentionlog", "all", "inspect", "vault"),
    access("cartrelease", "read", "release", "queue"),
    access("glazesamples", "any", "release", "samples"),
    access("rulereserve", "all", "release", "inventory"),
    access("mapcheckpoint", "any", "inspect", "registry"),
    http("fixturecatalog", 409, "PINNED", 429, "RATE_LIMITED", False, "attempts"),
    http("resinregistry", 422, "SEALED", 403, "AUTHENTICATION", True, "nested"),
    http("sheetdirectory", 409, "RETIRED", 410, "UNEXPECTED_STATUS", False, "nested"),
    http("ironstock", 422, "LOCKED", 401, "AUTHENTICATION", True, "flat"),
    http("threadregistry", 422, "ARCHIVED", 429, "RATE_LIMITED", False, "attempts"),
    http("presscatalog", 409, "CLOSED", 503, "UNEXPECTED_STATUS", False, "nested"),
    http("benchinventory", 409, "ON_HOLD", 403, "AUTHENTICATION", True, "flat"),
    http("potteryregistry", 422, "UNAVAILABLE", 410, "UNEXPECTED_STATUS", False, "flat"),
    *(invariant(domain, n + 1, n + 15, n % 2 == 0) for n, domain in enumerate(
      ("spindleforces", "lamination", "mouldloads", "railalignment", "windingtrial", "boretesting", "rackproof", "paneltest"))),
)
