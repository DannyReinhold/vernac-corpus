"""Non-REST ports, native bindings and typed service results."""
from dataclasses import replace
from pathlib import Path
import sys

EVIDENCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EVIDENCE / "hard-skills-v4"))
from cases import rating
from models import Case


def port(domain, base, mode):
    ns = f"workshop.{domain}"
    numeric = "self.offset()" if mode != "scaled" else "self.offset() * 2"
    adapter = (f"return Reading.of(Math.max(-99, {base} + {numeric}));" if mode == "bounded" else
               f"return Reading.of({base} + {numeric});")
    option = mode == "native"
    port_args = "Reading adjustment" if option else ""
    if option:
        adapter = "return Reading.of(adjustment.tenths() + self.offset());"
    mode_block = " java"
    start_val = base if option else 0
    invocation = f"return probe current: (Reading tenths: {base})." if option else "return probe current."
    model = f'''value Reading(int tenths) validates {{
    require (self tenths >= -99) else BelowRange.
}};

port ReadingProbe {{
    Reading current({port_args});
}}

adapter ConfiguredProbe implements ReadingProbe {{
    configuration {{
        int offset from "{ns}.offset";
    }}
    behavior {{
        public Reading current({port_args}){mode_block} {{
            {adapter}
        }}
    }}
}}

usecase ReadConfigured() returns Reading uses ReadingProbe probe behavior {{
    execute vernac {{
        {invocation}
    }}
}};
'''
    if option:
        task = f"ReadingProbe.current takes a Reading adjustment and returns a Reading. The adapter adds its configured offset. ReadConfigured constructs Reading({base}) and passes it through the port."
    elif mode == "bounded":
        task = f"ReadingProbe.current takes no arguments and returns a Reading. The configured adapter adds offset to {base} and clamps at -99. ReadConfigured delegates through its bound port."
    else:
        task = f"ReadingProbe.current takes no arguments and returns a Reading. The configured adapter adds twice its offset to {base}. ReadConfigured delegates through its bound port."
    return Case("port", domain, model,
                f"Declare Reading with named int tenths and minimum -99 (BelowRange). Bind integer offset to {ns}.offset. {task}",
                {"acceptsOrdinaryReading": [f"given measured = Reading({start_val});",
                                             f"expect measured.tenths equals {start_val};"],
                 "rejectsBelowRange": ["expect Reading(-100) is invalid;"]}, (base, mode))


def native(domain, strict, reverse):
    begin, end = ("ACTIVE", "PAUSED") if reverse else ("DRAFT", "ACTIVE")
    limit, good, bad = 5, (5 if strict else 4), (4 if strict else 6)
    compare = "==" if strict else "<="
    model = f'''id ControlId;
value Stage = DRAFT | ACTIVE | PAUSED;
value Load(int units) validates {{
    require (self units >= 1) else InvalidLoad.
}};

aggregate Control[ControlId](mut Stage stage, Load limit) behavior {{
    modify void transition(Load requested) vernac {{
        let effective = requested units.
        require (self stage == Stage {begin}) else InvalidStage.
        require (effective {compare} (self limit units)) else InvalidLoad.
        self stage = Stage {end}.
    }}
}} list Controls;
'''
    scenarios = {
        "transitionsOnValidLoad": [f"given unit = Control(Stage.{begin}, Load({limit}));",
                                   f"when unit.transition(Load({good}));",
                                   f"expect unit.stage equals Stage.{end};"],
        "badLoadKeepsStage": [f"given unit = Control(Stage.{begin}, Load({limit}));",
                                f"when unit.transition(Load({bad})) rejects InvalidLoad;",
                                f"expect unit.stage equals Stage.{begin};"],
        "rejectsWrongStage": [f"given unit = Control(Stage.{end}, Load({limit}));",
                               f"when unit.transition(Load({good})) rejects InvalidStage;",
                               f"expect unit.stage equals Stage.{end};"],
    }
    task = (f"Control identified by ControlId transitions from {begin} to {end}. Stage also declares the remaining member "
            "of DRAFT, ACTIVE and PAUSED. Load has positive integer units (InvalidLoad). Read requested.units into a local "
            "binding and compare it to the aggregate's immutable Load limit. Reject a wrong source state as InvalidStage "
            f"or a load that {'does not equal' if strict else 'exceeds'} the limit as InvalidLoad, keeping the previous state.")
    return Case("native", domain, model, task, scenarios, (begin, end, good, bad))


def service(domain, operation, rule, expected):
    case = rating(domain, operation, rule, expected, "weighted")
    model = case.model.replace("returns Score uses BatchRepository ledger", "returns (BatchId assessedId, Score score) uses BatchRepository ledger")
    model = model.replace("return self.rating().rate(self.ledger().byId(id));",
                          "return Result.of(id, self.rating().rate(self.ledger().byId(id)));")
    task = case.task + " Return the assessed BatchId and Score as an explicitly named compound result."
    return replace(case, model=model, task=task, probe=(expected, "compound"))


CASES = (
    port("dryinggauge", 12, "native"), port("loftbaseline", 17, "scaled"),
    port("polishingbias", -30, "bounded"), port("latheprobe", 83, "native"),
    port("airflowmeter", 36, "scaled"), port("threadsensor", -75, "bounded"),
    *(native(domain, strict, reverse) for domain, strict, reverse in (
        ("oarinspection", True, False), ("loomturn", False, False),
        ("riggingpause", True, True), ("glassfiring", False, True),
        ("rollerset", True, False), ("grinderpause", False, True))),
    service("coilcredits", "total += Math.min(item.quantity().units(), 2) * item.weight().units();",
            "sums the weighted quantity capped at two pieces per parcel", 18),
    service("blendtally", "total += Math.abs(item.quantity().units() - item.weight().units());",
            "sums absolute differences between quantity and weight", 8),
    service("loadscreen", "if (item.quantity().units() > item.weight().units()) total += item.quantity().units();",
            "sums quantities strictly greater than their weights", 9),
    service("coatinglots", "total += Math.min(item.quantity().units(), item.weight().units());",
            "sums the smaller of quantity and weight for each parcel", 6),
    service("brushloads", "total = Math.max(total, item.quantity().units() + item.weight().units());",
            "takes the maximum sum of quantity and weight for one parcel", 8),
    service("fractionsorter", "total += item.quantity().units() / item.weight().units();",
            "sums integer quotients of quantity divided by weight", 5),
)
