"""Domain contracts shared by the fixture renderer and runtime probe."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    family: str
    domain: str
    model: str
    task: str
    scenarios: dict[str, list[str]]
    probe: tuple

    @property
    def namespace(self):
        return f"workshop.{self.domain}"

    @property
    def id(self):
        return f"exercise-impl-{self.family}-{self.domain}"


def collections(domain, shape, limit):
    addition = {
        "capacity": f'''if (self.placements().size() >= {limit})
            throw new IllegalStateException("PlanFull");''',
        "budget": f'''if (self.used().units() + placement.amount().units() > {limit})
            throw new IllegalStateException("BudgetExceeded");''',
        "unique": '''if (self.placements().asList().stream().anyMatch(p -> p.code().equals(placement.code())))
            throw new IllegalStateException("DuplicatePlacement");''',
    }[shape]
    if domain == "toolstaging":
        addition = addition.replace("p.code().equals(placement.code())",
                                    "p.code().string().equalsIgnoreCase(placement.code().string())")
    change = {
        "capacity": """
    modify void remove(PlacementId id) java {
        var existing = self.placements().by(id).orElseThrow();
        self.placements(self.placements().minusId(id));
        self.used(Used.of(self.used().units() - existing.amount().units()));
    }""",
        "budget": """
    modify void clear() java {
        self.placements(Placements.empty());
        self.used(Used.of(0));
    }""",
        "unique": """
    read int placementCount() java {
        return self.placements().size();
    }""",
    }[shape]
    contract = {
        "capacity": f"Reject placing more than {limit} entities with PlanFull. Add remove by entity ID and subtract the removed quantity.",
        "budget": f"Reject an addition whose quantity would exceed {limit} total units with BudgetExceeded. Add clear to reset collection and total.",
        "unique": "Reject a repeated placement code with DuplicatePlacement. Expose placementCount separately from the total quantity.",
    }[shape]
    if domain == "toolstaging":
        contract += " Compare codes case-insensitively."
    model = f'''id PlanId;
id PlacementId;

value PlacementCode(String) validates {{
    require !(self string isBlank) else BlankPlacementCode.
}};
value Quantity(int units) validates {{
    require (self units > 0) else NonpositiveQuantity.
}};
value Used(int units) validates {{
    require (self units >= 0) else NegativeUse.
}};

entity Placement[PlacementId](PlacementCode code, Quantity amount) list Placements;

aggregate Plan[PlanId](mut Placements placements, mut Used used) behavior {{
    modify void place(Placement placement) java {{
        {addition}
        self.placements(self.placements().plus(placement));
        self.used(Used.of(self.used().units() + placement.amount().units()));
    }}
{change}
}} list Plans;
'''
    scenarios = {
        "tracksPlacedAmount": [
            "given plan = Plan(Placements(), Used(0));",
            'when plan.place(Placement(PlacementCode("A"), Quantity(2)));',
            "expect (plan used units == 2);",
        ],
        "rejectsZeroAmount": ["expect Quantity(0) is invalid;"],
    }
    return Case("entity", domain, model,
                "Model Plan with contained Placement entities, nonblank codes and positive quantities. "
                "Track the running sum of placement quantities. " + contract,
                scenarios, (shape, limit))


def service(domain, operation, threshold):
    compute, contract = {
        "weighted": ("total += item.quantity().units() * item.weight().units();",
                     "sum quantity multiplied by weight over each parcel"),
        "handling": ("total += item.quantity().units() * item.weight().units() + 2;",
                     "sum quantity multiplied by weight plus two handling units for each parcel"),
        "excess": (f"total += Math.max(0, item.quantity().units() - {threshold}) * item.weight().units();",
                   f"sum the quantity strictly above the per-parcel allowance of {threshold}, weighted per parcel"),
        "eligible": (f"if (item.weight().units() >= {threshold}) total += item.quantity().units();",
                     f"sum quantities only for parcels whose weight is at least {threshold}"),
    }[operation]
    model = f'''id BatchId;
id ParcelId;

value Quantity(int units) validates {{
    require (self units > 0) else NonpositiveQuantity.
}};
value Weight(int units) validates {{
    require (self units > 0) else NonpositiveWeight.
}};
value Score(int units);

entity Parcel[ParcelId](Quantity quantity, Weight weight) list Parcels;

aggregate Batch[BatchId](mut Parcels parcels) behavior {{
    modify void append(Parcel parcel) java {{
        self.parcels(self.parcels().plus(parcel));
    }}
}} list Batches;

repository BatchRepository for Batch {{}}

service BatchRating behavior {{
    public Score rate(Batch batch) java {{
        int total = 0;
        for (var item : batch.parcels().asList()) {{
            {compute}
        }}
        return Score.of(total);
    }}
}};

usecase RateBatch(BatchId id) returns Score uses BatchRepository batches, BatchRating rating behavior {{
    execute java {{ return self.rating().rate(self.batches().byId(id)); }}
}};
'''
    return Case("service", domain, model,
                "Model Batch with a collection of Parcel entities, each with a positive quantity and weight. "
                "Provide append and a repository. In BatchRating.rate, " + contract +
                ". An empty batch scores zero. RateBatch loads by ID and delegates without saving.",
                {"rejectsZeroQuantity": ["expect Quantity(0) is invalid;"],
                 "rejectsNegativeWeight": ["expect Weight(-1) is invalid;"]}, (operation, threshold))


def event(domain, trigger, threshold):
    recorded = trigger != "transient"
    condition = "" if trigger == "transient" else (
        f"if (tracker.readings().units() == {threshold}) " if trigger == "threshold"
        else "if (tracker.readings().units() % 2 == 0) "
    )
    condition_text = {"transient": "on every registration", "threshold": f"only when the new count reaches {threshold}",
                      "even": "only when the new count is even"}[trigger]
    model = f'''id TrackerId;
value ReadingCount(int units) validates {{
    require (self units >= 0) else NegativeCount.
}};

aggregate Tracker[TrackerId](mut ReadingCount readings) behavior {{
    modify void register() java {{
        self.readings(ReadingCount.of(self.readings().units() + 1));
    }}
}} list Trackers;

repository TrackerRepository for Tracker {{}}
{"recorded " if recorded else ""}event ReadingRegistered(TrackerId trackerId, ReadingCount count);

port ReadingJournal {{
    void append(TrackerId trackerId, ReadingCount count);
}}

synchronous listener WriteReading on ReadingRegistered uses ReadingJournal journal behavior {{
    execute {{ journal append: (event trackerId) count: (event count). }}
}}

usecase RegisterReading(TrackerId id) returns ReadingCount uses TrackerRepository trackers behavior {{
    execute java {{
        var tracker = self.trackers().byId(id);
        tracker.register();
        self.trackers().save(tracker);
        {condition}self.emit(ReadingRegistered.create(id, tracker.readings()));
        return tracker.readings();
    }}
}};
'''
    start = threshold - 2 if trigger == "threshold" else threshold
    return Case("event", domain, model,
                "Model a Tracker with a nonnegative reading count and a register operation that increments it. "
                "RegisterReading loads, registers, saves, and returns the new count. Emit a "
                + ("recorded" if recorded else "transient") + f" ReadingRegistered event {condition_text}, "
                "with tracker ID and post-update count. Synchronous WriteReading passes both values to ReadingJournal.append.",
                {"incrementsCount": [f"given tracker = Tracker(ReadingCount({start}));",
                                     "when tracker.register();", f"expect (tracker readings units == {start + 1});"],
                 "rejectsNegativeCount": ["expect ReadingCount(-1) is invalid;"]},
                (recorded, start, {"transient": [1, 2, 3], "threshold": [2], "even": [i for i in range(1, 4) if (start + i) % 2 == 0]}[trigger]))


def roles(domain, mode, action):
    ns = f"workshop.{domain}"
    changes = action == "release"
    body = ("item.release();\n        self.items().save(item);\n        return item.code();"
            if changes else "return item.code();")
    model = f'''id WorkId;
value WorkCode(String) validates {{
    require !(self string isBlank) else BlankWorkCode.
}};
value WorkPhase = DRAFT | RELEASED;
aggregate Work[WorkId](WorkCode code, mut WorkPhase phase) behavior {{
    modify void release() vernac {{
        require (self phase == WorkPhase DRAFT) else AlreadyReleased.
        self phase = WorkPhase RELEASED.
    }}
}} list Works;
repository WorkRepository for Work {{}}

permission DeskPermissions {{
    READ;
    RELEASE;
}}
role {ns}.Observer {{
    permission DeskPermissions.READ;
}}
role {ns}.Coordinator {{
    permission DeskPermissions.READ;
    permission DeskPermissions.RELEASE;
}}

usecase HandleWork(WorkId id) returns WorkCode
requires {"any" if mode == "any" else "all"} {{
    permission DeskPermissions.READ on id;
{"" if mode == "read" else "    permission DeskPermissions.RELEASE on id;"}
}}
uses WorkRepository items
behavior {{
    execute java {{
        var item = self.items().byId(id);
        {body}
    }}
}};
'''
    text = {"read": "READ", "all": "both READ and RELEASE", "any": "either READ or RELEASE"}[mode]
    return Case("authorization", domain, model,
                f"Define Observer with READ and Coordinator with both READ and RELEASE in {ns}. "
                f"HandleWork requires {text} on the requested WorkId. Work has a nonblank code and DRAFT/RELEASED phases. "
                "Its release operation accepts DRAFT only. HandleWork loads the item after authorization, "
                + ("releases and saves it, then returns its code." if changes else "returns its code and never saves it."),
                {"releasesDraftOnce": ['given item = Work(WorkCode("W"), WorkPhase.DRAFT);',
                                       "when item.release();", "expect item.phase equals WorkPhase.RELEASED;",
                                       "when item.release() rejects AlreadyReleased;"],
                 "rejectsBlankCode": ['expect WorkCode(" ") is invalid;']}, (mode, changes))


def rest(domain, status, code, error_status, category, local):
    ns = f"workshop.{domain}"
    nested = domain in {"clayinventory", "stoneinventory", "glazeinventory"}
    field = "meta.code" if nested else "code"
    problem = "schema Problem(Meta? meta);\n    schema Meta(String? code);" if nested else "schema Problem(String? code);"
    model = f'''id StockId;
value BinCode(String) validates {{
    require !(self string isBlank) else BlankBinCode.
}};
value LookupRejection = BLOCKED;

port StockLookup {{
    BinCode? lookup(StockId);
}}

adapter StockHttp implements StockLookup {{
    configuration {{
        URI baseUri from "{ns}.base-url";
    }}
    rest {{
        client http;
        base baseUri;
        BinCode? lookup(StockId id) {{
            GET "/stock/{{id}}";
            path "id" <- id;
            response Payload using toCode;
            on 404 absent;
            errors {{
                response Problem;
                when status = {status} and response.{field} = "{code}"
                then reject LookupRejection.BLOCKED "Stock lookup rejected";
                when status = {error_status}
                then fail {"local" if local else "remote"} {category} "Stock lookup failed";
                otherwise default;
            }}
        }}
    }}
    schema Payload(String bin);
    {problem}
    mapping toCode: BinCode <- Payload {{ string <- source.bin; }}
}}

usecase LocateStock(StockId id) returns BinCode? uses StockLookup stock behavior {{
    execute java {{ return self.stock().lookup(id); }}
}};
'''
    return Case("rest", domain, model,
                "LocateStock delegates to StockLookup, a configured HTTP GET /stock/{id} with bound ID. Map the JSON bin "
                "property to the optional nonblank BinCode. 404 returns absent. "
                f"HTTP {status} with JSON {field} equal to {code} yields domain rejection BLOCKED. "
                f"HTTP {error_status} fails {'locally' if local else 'remotely'} as {category}. Other errors use default handling.",
                {"acceptsBin": ['given code = BinCode("A-2");', 'expect (code string == "A-2");'],
                 "rejectsBlankBin": ['expect BinCode(" ") is invalid;']},
                (status, code, error_status, category, local, nested))


CASES = (
    collections("kilnloading", "capacity", 2), collections("cartloading", "capacity", 3),
    collections("resinblend", "budget", 7), collections("seedmixture", "budget", 9),
    collections("patternboard", "unique", 0), collections("toolstaging", "unique", 0),
    service("mailweights", "weighted", 0), service("cratemasses", "handling", 0),
    service("paintallowance", "excess", 2), service("threadallowance", "excess", 3),
    service("drystock", "eligible", 3), service("quarrybins", "eligible", 5),
    event("presscounter", "threshold", 2), event("millingcycles", "threshold", 4),
    event("cellarprobes", "even", 0), event("kilnreadings", "even", 1),
    event("lightchecks", "transient", 0), event("airreadings", "transient", 2),
    roles("patternaccess", "read", "inspect"), roles("glassrelease", "read", "release"),
    roles("auditrelease", "all", "release"), roles("mapinspection", "all", "inspect"),
    roles("soundarchive", "any", "inspect"), roles("fablabrelease", "any", "release"),
    rest("dyeinventory", 409, "LOCKED", 429, "RATE_LIMITED", False),
    rest("clayinventory", 422, "SEALED", 429, "RATE_LIMITED", False),
    rest("yarninventory", 409, "HELD", 401, "AUTHENTICATION", True),
    rest("stoneinventory", 422, "BLOCKED", 403, "AUTHENTICATION", True),
    rest("waxinventory", 409, "FROZEN", 410, "UNEXPECTED_STATUS", False),
    rest("glazeinventory", 422, "CLOSED", 503, "UNEXPECTED_STATUS", False),
)
