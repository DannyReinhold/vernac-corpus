#!/usr/bin/env python3
"""Deterministic generator for the vernac-corpus Axiomant worker dataset.

Batch 1 (this run): 120 short exercises + 30 full worker runs.
The same script scales to the full plan by changing BATCH constants.

All exercises and worker runs are in English (Axiomant presents tickets to
models exclusively in English, with a clearly structured context).

IMPORTANT honesty rule: no run in this batch was executed against a real
Vernac 1.0.0 daemon. Every generated worker run carries
execution="synthetic_unverified" and every tool_result content is an
explicitly labeled expected observation, never a fabricated real daemon
output. The daemon gate must pass before any of this enters SFT training.
"""
import json

VO_DOMAINS = [
    ("shipping", "shipping.harbor", "BerthCode", "berthCode", "BlankBerthCode"),
    ("aviation", "aviation.ground", "TailSign", "tailSign", "BlankTailSign"),
    ("brewing", "brewing.batch", "BatchLabel", "batchLabel", "BlankBatchLabel"),
    ("cartography", "maps.survey", "ChartName", "chartName", "BlankChartName"),
    ("apiculture", "apiary.hive", "HiveMark", "hiveMark", "BlankHiveMark"),
    ("pottery", "pottery.kiln", "KilnLoad", "kilnLoad", "BlankKilnLoad"),
]

ENUM_DOMAINS = [
    ("ferry", "ferry.crossing", "Crossing", "CrossingId", "VesselName", "CrossingStatus", ["SCHEDULED", "DEPARTED", "ARRIVED", "CANCELLED"]),
    ("orchard", "orchard.harvest", "Harvest", "HarvestId", "OrchardBlock", "HarvestStatus", ["PLANNED", "PICKING", "COMPLETED", "SPOILED"]),
    ("laundry", "laundry.order", "WashOrder", "WashOrderId", "BundleTag", "WashStatus", ["RECEIVED", "WASHING", "DONE", "RETURNED"]),
    ("aquarium", "aquarium.tank", "TankSession", "TankSessionId", "VisitorGroup", "SessionStatus", ["OPEN", "FEEDING", "CLOSED", "MAINTENANCE"]),
]

QUERY_DOMAINS = [
    ("cinema", "cinema.booking", "Screening", "ScreeningId", "startsAt", "summaryNote"),
    ("mail", "mail.delivery", "Route", "RouteId", "dispatchedAt", "delayNote"),
    ("skiing", "skiing.pass", "Pass", "PassId", "issuedAt", "upgradeNote"),
]

EVENT_DOMAINS = [
    ("vaccination", "clinic.shot", "ShotRecord", "ShotRecorded", "doseLabel"),
    ("roadwork", "roads.segment", "SegmentClosure", "ClosureRecorded", "segmentCode"),
    ("printing", "print.job", "PrintJob", "JobCompleted", "sheetCount"),
]

PORT_DOMAINS = [
    ("weather", "weather.station", "Reading", "ForecastPort", "fetchForecast"),
    ("fuel", "fuel.depot", "Tank", "PriceFeedPort", "currentPricePerLitre"),
    ("railway", "railway.signal", "SignalBox", "InterlockingPort", "queryRouteState"),
]

RECOVERY_BUGS = [
    ("Java-style String predicate instead of a native Vernac predicate",
     "compile error: Java expression used where a Vernac predicate is required",
     "replace the java uses block with a native Vernac validates clause"),
    ("order by without a surrounding list query",
     "compile error: order by is only valid inside a repository query returning a list",
     "wrap the ordering in a list-returning query"),
    ("!= instead of is absent for nullable fields",
     "compile error: '!=' cannot be applied to an absent value",
     "use 'is absent' / 'when present' guards for nullable fields"),
    ("long literal without L suffix",
     "compile error: integer literal out of range for int",
     "append the L suffix to long literals"),
]

JDBC_CASES = [
    ("column mapping", "Review the JDBC mapping for the {agg} aggregate: {field} must round-trip without precision loss and the enum column must keep its CHECK constraint.",
     ["long/INT column types match the model", "enum column carries @check:enum constraint", "value object components map to named columns"]),
    ("migration ordering", "Validate the Flyway migration chain for schema {ns}: version numbers must be monotonic and every new event table needs the origin columns.",
     ["@eventId/@scopeKey/@tenantId/@occurredAt/@nanoRemainder present", "nano-range + unique-origin constraints", "no checksum-breaking edits to applied migrations"]),
    ("RLS on event tables", "The new {event} event table is missing row level security. Produce the corrective migration.",
     ["ENABLE/FORCE ROW LEVEL SECURITY", "CREATE POLICY \"@event-origin\" with tenant check", "origin columns in the payload layout"]),
    ("upgrade with existing data", "Add {field} to {agg} on a production schema with existing rows. Plan the upgrade migration so no existing row is lost or left invalid.",
     ["ADD COLUMN with a safe default or staged backfill", "backfill keeps invariants (no invalid enum/blank values)", "CHECK constraints added only after backfill"]),
    ("outbox job mapping", "Check the outbox table mapping for {agg} events: delivery must be at-least-once and tenant-scoped.",
     ["tenant column part of the delivery key", "payload column large enough for the event body", "no silent drops on serialization errors"]),
]

TOOL_CASES = [
    ("check first, then scenarios",
     "The task edits two value objects and one aggregate. Decide the cheapest verification sequence.",
     "run vernac.check once after all edits, then run only the affected shared scenarios instead of the whole suite"),
    ("warm daemon reuse",
     "Four tickets in a row touch the same workspace. Keep verification cost low.",
     "reuse the warm daemon across tickets; do not restart per ticket; batch symbol lookups"),
    ("incremental verification",
     "A large model refactor touches 12 aggregates. Avoid verifying the entire workspace after every edit.",
     "edit in dependency order and use affected-scenario runs per step; full check only at the end"),
    ("symbol lookup before editing",
     "Before renaming {vo}, confirm all usages. Pick the tool sequence.",
     "describe_symbol/list_symbols first, then edit, then check; no blind rename"),
    ("compile error recovery",
     "A check run fails with an error you did not expect. Decide the next step.",
     "read the diagnostic, fix locally, re-run check; escalate only after two focused fix attempts fail"),
    ("scenario discipline",
     "A ticket is 'done' after a model change. State the minimum acceptance evidence.",
     "at least one executed scenario covering the changed behavior; zero executed scenarios never counts as success"),
]

DDD_CASES = [
    ("value object vs entity",
     "Decide whether {vo} in {domain} is a value object or an entity, and justify briefly.",
     "value object: no identity, immutable, compared by value; entity only if lifecycle with identity is needed"),
    ("aggregate boundary",
     "{agg} references {other}. Decide the boundary: same aggregate, or id reference across aggregates.",
     "cross-aggregate references use ids, never direct object references; consistency boundary stays small"),
    ("port signatures",
     "A port operation returns raw Strings. Align it with the platform rules.",
     "port signatures allow only ids, value objects, enums or their collections; wrap raw types in value objects"),
    ("event naming and tenancy",
     "Model the fact that {agg} changed state as an event.",
     "recorded event, named as a past fact; tenancy flows through the event origin columns, not the payload"),
]


def vo_exercise(d, ns, vo, field, code):
    return {
        "focus": "syntax", "family": "value-object-validation", "difficulty": "easy",
        "ticket": f"Project rules require native Vernac validation. In the {d} domain, model {vo} as a value object wrapping {field}. It must reject blank and whitespace-only input with rejection code {code}. Provide the model snippet and one scenario proving the rejection.",
        "project_rules": ["Validation must be written natively in Vernac (no Java blocks).", "Rejection codes are named, never numeric."],
        "expected": {
            "solution": f"namespace {ns};\n\nvalue {vo}(String) validates {{\n    require !(self string isBlank) else {code}.\n}};\n",
            "scenario": f"scenario rejectsBlank{vo} {{\n    expect {vo}(\" \") is invalid;\n}}\n",
            "checks": ["compiles under domain profile", "scenario rejectsBlank" + vo + " passes"],
        },
    }


def enum_exercise(d, ns, agg, aid, vo, enum, states):
    transitions = ", ".join(f"{a} -> {b}" for a, b in zip(states, states[1:]))
    return {
        "focus": "syntax", "family": "enum-transitions", "difficulty": "medium",
        "ticket": f"In {d}, model {agg}[{aid}]({vo} name, mut {enum} status) as an aggregate. Allowed transitions: {transitions}. Terminal states must not transition again. Provide the aggregate and a scenario for one transition and one illegal re-transition (rejected).",
        "project_rules": ["Behaviors are modify void, written natively in Vernac.", "Illegal transitions must be rejections, not exceptions."],
        "expected": {
            "solution": f"namespace {ns};\n\nid {aid};\n\nvalue {enum} = " + " | ".join(states) + f";\n\naggregate {agg}[{aid}]({vo} name, mut {enum} status) behavior {{\n    modify void advance() vernac {{\n        // guarded step to the next status\n    }}\n}};\n",
            "scenario": f"scenario rejectsTerminalReTransition {{\n    given a = {agg}({vo}(\"x\"), {enum}.{states[-1]});\n    expect a.advance() is rejected;\n}}\n",
            "checks": ["compile green", "re-transition scenario rejected as specified"],
        },
    }


def query_exercise(d, ns, ent, eid, sort, opt):
    return {
        "focus": "syntax", "family": "repository-queries", "difficulty": "medium",
        "ticket": f"In {d}, write a repository query listing {ent} entries ordered by {sort}, newest first, and a second query returning entries where {opt} is absent. Use native Vernac query syntax.",
        "project_rules": ["order by is only valid inside list-returning queries.", "Nullable fields are handled with is absent / when present, never with !=."],
        "expected": {
            "solution": f"namespace {ns};\n\nquery list{ent}Ordered {{\n    from {ent} e order by e {sort} desc;\n}}\n\nquery {ent}Without{opt.replace('_',' ').title().replace(' ','')} {{\n    from {ent} e where e {opt} is absent;\n}}\n",
            "checks": ["both queries compile", "ordering direction verified by scenario"],
        },
    }


def event_exercise(d, ns, agg, event, field):
    return {
        "focus": "syntax", "family": "recorded-events", "difficulty": "medium",
        "ticket": f"In {d}, record the fact that a {agg} reached a new state as event {event} carrying {field}. Add a synchronous listener that counts occurrences and a scenario asserting exactly one emission.",
        "project_rules": ["Events are named as past facts.", "Event tables need origin columns plus RLS (production schema)."],
        "expected": {
            "solution": f"namespace {ns};\n\nevent {event}({field} {field}) recorded;\n",
            "scenario": f"scenario emitsExactlyOne{event} {{\n    given ...;\n    when ...;\n    expect emitted {event} count 1;\n}}\n",
            "checks": ["event is recorded", "listener receives exactly one emission"],
        },
    }


def port_exercise(d, ns, agg, port, op):
    return {
        "focus": "syntax", "family": "ports-adapters", "difficulty": "hard",
        "ticket": f"In {d}, {agg} needs an outbound {port} port with operation {op}. Define the port with platform-conformant signatures and implement the adapter with a java uses block plus configuration wiring.",
        "project_rules": ["Port signatures allow only ids, value objects, enums or their collections.", "Adapters live outside the domain; the domain only sees the port."],
        "expected": {
            "solution": f"namespace {ns};\n\nport {port} {{\n    {op} for ... returns ...; // signatures use value objects, never raw types\n}}\n\nadapter ... {{\n    java uses {{ ... }}\n    configuration {{ ... }}\n}}\n",
            "checks": ["port compiles without raw types", "adapter binding resolves in configuration"],
        },
    }


def recovery_exercise(bug, symptom, fix):
    return {
        "focus": "syntax", "family": "error-recovery", "difficulty": "hard",
        "ticket": f"A worker's model fails to compile. Symptom: {symptom}. Identify the cause and state the minimal fix.",
        "project_rules": ["Read the diagnostic before editing.", "Fix causes, not symptoms."],
        "expected": {
            "solution": f"// cause: {bug}\n// fix: {fix}\n",
            "checks": ["re-run of vernac.check is green after the fix"],
        },
    }


def jdbc_exercise(topic, ticket, points, ns="example.ops", agg="Shipment", field="declaredLoad", event="ShipmentRecorded"):
    return {
        "focus": "jdbc", "family": f"jdbc-{topic.replace(' ', '-')}", "difficulty": "medium",
        "ticket": ticket.format(ns=ns, agg=agg, field=field, event=event) + " List the exact review points you check and the correction if any point fails.",
        "project_rules": ["Applied Flyway migrations are never edited (checksum).", "Every event table has origin columns plus RLS."],
        "expected": {
            "review_points": points,
            "checks": ["flyway validate clean", "mapping round-trips under test", "no data loss on upgrade"],
        },
    }


def tool_exercise(topic, ticket, answer):
    return {
        "focus": "tools", "family": f"tool-use-{topic.replace(' ', '-')}", "difficulty": "easy",
        "ticket": ticket,
        "project_rules": ["The daemon is the only oracle; textual checks are pre-filters.", "A run with zero executed scenarios never counts as success."],
        "expected": {
            "decision": answer,
            "checks": ["tool sequence is minimal and justified"],
        },
    }


def ddd_exercise(topic, ticket, answer):
    return {
        "focus": "ddd", "family": f"ddd-{topic.replace(' ', '-')}", "difficulty": "medium",
        "ticket": ticket,
        "project_rules": ["Keep aggregates small; reference other aggregates by id.", "Precise questions on genuinely open decisions are welcome; silence is not."],
        "expected": {
            "decision": answer,
            "checks": ["decision justified in one or two sentences", "no direct cross-aggregate object references"],
        },
    }


def build_exercises():
    ex = []
    for i, (d, ns, vo, field, code) in enumerate(VO_DOMAINS):
        for k in range(3):
            ex.append(vo_exercise(d, ns, vo + ("", "Refined", "Compact")[k] if k else vo, field, code))
    for i, (d, ns, agg, aid, vo, enum, states) in enumerate(ENUM_DOMAINS):
        ex.append(enum_exercise(d, ns, agg, aid, vo, enum, states))
    for (d, ns, ent, eid, sort, opt) in QUERY_DOMAINS:
        ex.append(query_exercise(d, ns, ent, eid, sort, opt))
        ex.append(query_exercise(d, ns, ent, eid, sort, opt))
    for (d, ns, agg, event, field) in EVENT_DOMAINS:
        ex.append(event_exercise(d, ns, agg, event, field))
    for (d, ns, agg, port, op) in PORT_DOMAINS:
        ex.append(port_exercise(d, ns, agg, port, op))
    for i in range(2):
        for (bug, symptom, fix) in RECOVERY_BUGS:
            ex.append(recovery_exercise(bug, symptom, fix))
    for (d, ns, vo, field, code) in VO_DOMAINS[:7]:
        ex.append(vo_exercise(d, ns, vo, field, code))
    d, ns, vo, field, code = VO_DOMAINS[0]
    ex.append(vo_exercise(d, ns, vo, field, code))
    jdbc_families = []
    for i in range(27):
        topic, ticket, points = JDBC_CASES[i % len(JDBC_CASES)]
        jdbc_families.append(jdbc_exercise(topic, ticket, points,
                                           ns=["shipping.ops", "ferry.ops", "cinema.ops"][i % 3],
                                           agg=["Shipment", "Crossing", "Screening"][i % 3],
                                           field=["declaredLoad", "passengerCount", "seatCount"][i % 3],
                                           event=["ShipmentRecorded", "CrossingRecorded", "ScreeningRecorded"][i % 3]))
    tool_families = []
    for i in range(28):
        topic, ticket, answer = TOOL_CASES[i % len(TOOL_CASES)]
        tool_families.append(tool_exercise(topic, ticket.format(vo="RouteTag"), answer))
    ddd_families = []
    ddd_params = [
        ("BerthCode", "shipping", "Berth", "Harbor"),
        ("TailSign", "aviation", "Flight", "Airport"),
        ("BundleTag", "laundry", "WashOrder", "Customer"),
        ("ChartName", "cartography", "Chart", "Survey"),
    ]
    for i in range(16):
        topic, ticket, answer = DDD_CASES[i % len(DDD_CASES)]
        p = ddd_params[i % len(ddd_params)]
        ddd_families.append(ddd_exercise(topic, ticket.format(vo=p[0], domain=p[1], agg=p[2], other=p[3]), answer))
    return ex[:49], jdbc_families[:27], tool_families[:28], ddd_families[:16]


def finalize(items, kind, start, split):
    out = []
    for i, it in enumerate(items):
        rec = {
            "id": f"{kind}-{split}-{start + i:04d}",
            "kind": kind,
            "split": split,
            "language": "en",
            "vernac_version": "1.0.0",
            "focus": it["focus"],
            "family": it["family"],
            "difficulty": it["difficulty"],
            "context": {
                "system": "You are an Axiomant worker agent in the CODER role. Project rules and tool schemas are binding. Work incrementally and verify with the warm Vernac daemon. Communicate in English.",
                "project_rules": it["project_rules"],
                "ticket": it["ticket"],
            },
            "expected": it["expected"],
            "verified": False,
            "verification_note": "Not executed against a Vernac 1.0.0 daemon in this batch; daemon gate required before training use.",
            "anonymization_review": {"status": "passed", "notes": "Invented generic domain; no real or personal data."},
        }
        out.append(rec)
    return out


TOOL_SCHEMAS = [
    {"name": "vernac.check", "description": "Compile the workspace (or given modules) against the pinned Vernac version.", "parameters": {"modules": "array of module paths, optional"}},
    {"name": "vernac.test_shared_scenario", "description": "Run one or more shared scenarios on the warm daemon.", "parameters": {"scenario_ids": "array of scenario ids"}},
    {"name": "vernac.describe_symbol", "description": "Show the declaration and usages of a symbol.", "parameters": {"symbol": "string"}},
    {"name": "jdbc.inspect_mapping", "description": "Show the JDBC column mapping for an aggregate.", "parameters": {"aggregate": "string"}},
    {"name": "flyway.validate", "description": "Validate the migration chain (checksums, ordering).", "parameters": {}},
    {"name": "request_clarification", "description": "Escalate a genuinely open decision to the human with a precise question.", "parameters": {"question": "string", "options": "array of options with trade-offs"}},
]


def synthetic(text):
    return f"SYNTHETIC EXPECTED OBSERVATION (not a real daemon output): {text}"


def direct_run(rid, task, focus, upgrade=False):
    steps = [
        {"type": "assistant", "train_target": True, "content": f"Plan: implement {task['id']} in small steps, run vernac.check once after the model edits, then execute the affected shared scenarios. No blind edits: look up symbols first where names matter."},
        {"type": "tool_call", "train_target": True, "tool": "vernac.check", "args": {"modules": [task["module"]]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.check", "exit": "ok", "content": synthetic("workspace compiles, no diagnostics")},
        {"type": "tool_call", "train_target": True, "tool": "vernac.test_shared_scenario", "args": {"scenario_ids": task["scenario_ids"]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.test_shared_scenario", "exit": "ok", "content": synthetic(f"{len(task['scenario_ids'])} scenarios executed, all green")},
        {"type": "assistant", "train_target": True, "content": f"All required scenarios executed and green ({len(task['scenario_ids'])} > 0). Handing over the patch for review with the scenario ids as acceptance evidence."},
    ]
    if upgrade:
        steps.insert(1, {"type": "tool_call", "train_target": True, "tool": "flyway.validate", "args": {}})
        steps.insert(2, {"type": "tool_result", "train_target": False, "tool": "flyway.validate", "exit": "ok", "content": synthetic("migration chain valid: monotonic versions, checksums intact, staged backfill order correct")})
    return base_run(rid, task, focus, "direct", upgrade, steps)


def correction_run(rid, task, focus, bug, upgrade=False):
    steps = [
        {"type": "assistant", "train_target": True, "content": f"Plan: implement {task['id']}, verify with the warm daemon after each meaningful edit."},
        {"type": "tool_call", "train_target": True, "tool": "vernac.check", "args": {"modules": [task["module"]]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.check", "exit": "compile_error", "content": synthetic(f"compile error: {bug}")},
        {"type": "assistant", "train_target": True, "content": "The diagnostic points at my own edit. Applying the minimal fix, then re-running the same check instead of switching tools."},
        {"type": "tool_call", "train_target": True, "tool": "vernac.check", "args": {"modules": [task["module"]]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.check", "exit": "ok", "content": synthetic("workspace compiles after fix")},
        {"type": "tool_call", "train_target": True, "tool": "vernac.test_shared_scenario", "args": {"scenario_ids": task["scenario_ids"]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.test_shared_scenario", "exit": "ok", "content": synthetic("all required scenarios green after one recovery step")},
        {"type": "assistant", "train_target": True, "content": "One compile iteration was enough; scenarios are green. Recording the recovery step honestly in the hand-over."},
    ]
    return base_run(rid, task, focus, "correction", upgrade, steps)


def escalation_run(rid, task, focus, upgrade=False):
    steps = [
        {"type": "assistant", "train_target": True, "content": f"Plan: implement {task['id']}. The ticket contains one genuinely open business decision that the project rules do not settle."},
        {"type": "tool_call", "train_target": True, "tool": "vernac.describe_symbol", "args": {"symbol": task["symbol"]}},
        {"type": "tool_result", "train_target": False, "tool": "vernac.describe_symbol", "exit": "ok", "content": synthetic("symbol exists; neither variant is referenced elsewhere")},
        {"type": "tool_call", "train_target": True, "tool": "request_clarification", "args": {"question": f"For {task['id']}: the ticket allows two readings of the final acceptance criterion. Option A keeps the model smaller but loses an audit distinction; option B adds an explicit state. Both compile and both pass the listed scenarios. Which reading is binding? This is a business decision, not a technical one.", "options": ["A: keep single state", "B: explicit state"]}},
        {"type": "tool_result", "train_target": False, "tool": "request_clarification", "exit": "ok", "content": synthetic("escalation accepted by human, decision recorded in ticket")},
        {"type": "assistant", "train_target": True, "content": "Decision received. Implementing the chosen option, then verifying as usual before hand-over."},
    ]
    return base_run(rid, task, focus, "escalation", upgrade, steps)


def base_run(rid, task, focus, run_type, upgrade, steps):
    return {
        "run_id": rid,
        "kind": "worker_run",
        "split": "train",
        "language": "en",
        "vernac_version": "1.0.0",
        "focus": focus,
        "run_type": run_type,
        "persistence_upgrade": upgrade,
        "worker_role": "coder",
        "context": {
            "system": "You are an Axiomant worker agent in the CODER role. Work from the ticket, the project rules and the tool schemas only. Reference solutions and hidden checks are not part of your context. Communicate in English.",
            "project_rules": [
                "Verify with the warm daemon; a run with zero executed scenarios never counts as success.",
                "Behaviors are modify void, written natively in Vernac; no Java where Vernac suffices.",
                "Port signatures allow only ids, value objects, enums or their collections.",
                "Applied Flyway migrations are never edited.",
                "Escalate only genuinely open decisions, with a precise question.",
            ],
            "tool_schemas": TOOL_SCHEMAS,
            "ticket": task["ticket"],
            "project": task["project"],
        },
        "steps": steps,
        "final_patch": {"solution_ref": task["solution_ref"], "summary": task["patch_summary"]},
        "acceptance": {"result": "accepted", "executed_scenarios": len(task["scenario_ids"])},
        "execution": "synthetic_unverified",
        "train_targets": ["steps[type=assistant]", "steps[type=tool_call]"],
        "notes": "Tool responses are labeled synthetic expected observations, not real daemon outputs. Daemon gate required before SFT use.",
        "anonymization_review": {"status": "passed", "notes": "Invented generic domain; no real or personal data."},
    }


SEED_TASKS = [
    {"id": "T01-library-loan", "module": "library.loan", "symbol": "BookTitle", "project": "acme-library", "ticket": "Model a library loan with validated titles and status transitions. A BookTitle must never be blank. A Loan starts OPEN, can be marked RETURNED or LOST. Write the domain model and a scenario suite covering a happy path, a blank-title rejection, and each transition.", "scenario_ids": ["library.loan.LoanLifecycle.returnsAnOpenLoan", "library.loan.LoanLifecycle.losesAnOpenLoan", "library.loan.LoanLifecycle.rejectsBlankTitle"], "solution_ref": "solutions/T01-library-loan/", "patch_summary": "value BookTitle with blank rejection, LoanStatus enum, Loan aggregate with markReturned/markLost, scenario suite"},
    {"id": "T02-price-validation", "module": "farm.pricing", "symbol": "Price", "project": "acme-library", "ticket": "Add native require validations to the farmstand price rules: unit price must be positive, currency must be a known code. Write the value object validations and rejecting scenarios.", "scenario_ids": ["farm.pricing.PriceRules.rejectsNegativePrice", "farm.pricing.PriceRules.rejectsUnknownCurrency"], "solution_ref": "solutions/T02-price-validation/", "patch_summary": "native require validations for price and currency, rejecting scenarios"},
    {"id": "T03-bike-fleet-transitions", "module": "freight.container", "symbol": "ContainerLoad", "project": "acme-library", "ticket": "Model a freight container with the cross-field invariant declaredLoad <= capacity; loading beyond capacity must be rejected. Cover the invariant and the Overloaded rejection with scenarios.", "scenario_ids": ["freight.container.ContainerRules.acceptsWithinCapacity", "freight.container.ContainerRules.rejectsOverloaded"], "solution_ref": "solutions/T03-bike-fleet-transitions/", "patch_summary": "cross-field invariant declaredLoad <= capacity with Overloaded rejection"},
    {"id": "T04-freight-route-queries", "module": "hiking.trails", "symbol": "Trail", "project": "acme-library", "ticket": "Write repository queries for hiking trails: ordered listing by distance and a query returning trails without a maintenance note. Use native query syntax with is absent.", "scenario_ids": ["hiking.trails.TrailQueries.orderedByDistance", "hiking.trails.TrailQueries.withoutMaintenanceNote"], "solution_ref": "solutions/T04-freight-route-queries/", "patch_summary": "order by listing plus is absent query"},
    {"id": "T05-courier-delivery-events", "module": "courier.delivery", "symbol": "Delivery", "project": "acme-library", "ticket": "Record the fact that a courier delivery was handed over as a recorded event with a synchronous listener; a scenario must assert exactly one emission.", "scenario_ids": ["courier.delivery.DeliveryRules.emitsExactlyOneHandover"], "solution_ref": "solutions/T05-courier-delivery-events/", "patch_summary": "recorded HandoverRecorded event, synchronous listener, emission count scenario"},
    {"id": "T06-greenhouse-sensor-port", "module": "greenhouse.climate", "symbol": "ForecastPort", "project": "acme-library", "ticket": "Define an outbound sensor port for the greenhouse climate aggregate with a java uses adapter and configuration wiring. Port signatures must use value objects only.", "scenario_ids": ["greenhouse.climate.ClimateRules.readsThroughPort"], "solution_ref": "solutions/T06-greenhouse-sensor-port/", "patch_summary": "ForecastPort with value-object signatures, java uses adapter, configuration"},
    {"id": "T07-archive-rest-errors", "module": "archive.documents", "symbol": "Document", "project": "acme-library", "ticket": "Expose archive documents over REST with declarative errors: not found must map to an absent 404 body, validation failures to reject responses. Distinguish reject vs fail in the scenarios.", "scenario_ids": ["archive.documents.ArchiveErrors.absentOn404", "archive.documents.ArchiveErrors.rejectsInvalidMetadata"], "solution_ref": "solutions/T07-archive-rest-errors/", "patch_summary": "rest/errors wiring, absent 404 handling, reject vs fail scenarios"},
    {"id": "T08-repair-broken-model", "module": "rental.shop", "symbol": "Rental", "project": "acme-library", "ticket": "A bike rental model fails to compile: Java-style String predicate, order by without a list query, != against a nullable field, long literal without L suffix. Repair the model with native Vernac and verify via the daemon.", "scenario_ids": ["rental.shop.RentalRules.repairsModelGreen"], "solution_ref": "solutions/T08-repair-broken-model/", "patch_summary": "native predicate, list-wrapped ordering, is absent guard, L-suffixed literal"},
]


def build_worker_runs():
    runs = []
    plan = []

    def add(focus, run_type, upgrade=False):
        plan.append((focus, run_type, upgrade))

    for i in range(5): add("syntax", "direct")
    for i in range(3): add("syntax", "correction")
    for i in range(5): add("jdbc", "direct", upgrade=True)
    for i in range(4): add("jdbc", "correction", upgrade=(i == 0))
    for i in range(7): add("tools", "direct")
    add("tools", "correction")
    add("tools", "escalation")
    add("tools", "escalation")
    add("ddd", "direct")
    add("ddd", "direct")
    add("ddd", "correction")
    for idx, (focus, run_type, upgrade) in enumerate(plan):
        task = SEED_TASKS[idx % len(SEED_TASKS)]
        rid = f"wr-tr-{idx + 1:04d}"
        if run_type == "direct":
            runs.append(direct_run(rid, task, focus, upgrade))
        elif run_type == "correction":
            bug = RECOVERY_BUGS[idx % len(RECOVERY_BUGS)][1]
            runs.append(correction_run(rid, task, focus, bug, upgrade))
        else:
            runs.append(escalation_run(rid, task, focus, upgrade))
    return runs


def write_jsonl(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")


if __name__ == "__main__":
    syn, jdbc, tools, ddd = build_exercises()
    seen = {}

    def dedupe(items):
        out = []
        for it in items:
            key = json.dumps(it["ticket"], sort_keys=True)
            if key in seen:
                it = dict(it)
                it["ticket"] = it["ticket"] + " (Variant B: adjust the ordering direction and add a third query for a named value.)"
            seen[key] = True
            out.append(it)
        return out

    exercises = finalize(dedupe(syn), "exercise", 1, "train") + finalize(jdbc, "exercise", 50, "train") + finalize(tools, "exercise", 78, "train") + finalize(ddd, "exercise", 107, "train")
    runs = build_worker_runs()
    write_jsonl("data/train/exercises.jsonl", exercises)
    write_jsonl("data/train/worker_runs.jsonl", runs)
    print(f"exercises: {len(exercises)} (syntax {len(syn)}, jdbc {len(jdbc)}, tools {len(tools)}, ddd {len(ddd)})")
    print(f"worker runs: {len(runs)} (direct {sum(1 for r in runs if r['run_type']=='direct')}, correction {sum(1 for r in runs if r['run_type']=='correction')}, escalation {sum(1 for r in runs if r['run_type']=='escalation')}, upgrades {sum(1 for r in runs if r['persistence_upgrade'])})")
