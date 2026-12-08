"""Parameterized workspaces for compositional Vernac training."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]

FAMILIES = {
    "collection": (
        10,
        "observatorykits instrumentkits festivalcrates studiofixtures trailkits potterysets shelterboxes rehearsalsets",
    ),
    "query": (
        4,
        "readingrooms loanstations sailroutes makerbooths antennaarrays lecturehalls courierzones gardenplots",
    ),
    "event": (
        11,
        "specimendesk instrumentdesk rosterdesk routeaudit dockaudit weatheraudit supplyaudit siteaudit",
    ),
    "port": (
        6,
        "kilnprobes soundmeters greenhousegauges studiolevels windgauges watergauges lightmeters museumprobes",
    ),
    "rest": (
        7,
        "contractvault recordvault photovault seedvault scriptvault layoutvault ticketvault surveyvault",
    ),
    "authorization": (
        12,
        "patternreview manuscriptreview workshopreview plantingreview exhibitreview manualreview remotereview displayreview",
    ),
    "invariant": (
        0,
        "lensracks resinbins fibertubs pumpbanks tileheaps inkdrums paperstacks brickracks",
    ),
}


def source(seed, scope):
    return next(ROOT.glob(f"solutions/T{seed:02}-*/{scope}/**/*.vernac")).read_text()


def replace_names(text, mapping):
    return re.sub(
        r"\b(" + "|".join(sorted(mapping, key=len, reverse=True)) + r")\b",
        lambda match: mapping[match[0]],
        text,
    )


def suite(namespace, name, cases):
    return (
        f"namespace {namespace};\n\nsuite {name} {{\n"
        + "".join(
            f"    scenario {key} {{\n"
            + "".join(f"        {line}\n" for line in lines)
            + "    }\n\n"
            for key, lines in cases.items()
        )
        + "}\n"
    )


def cases_from(test):
    return {
        match[1]: [line.strip() for line in match[2].splitlines() if line.strip()]
        for match in re.finditer(r"scenario (\w+) \{(.*?)\n    }", test, re.S)
    }


def build(family, number):
    seed, names = FAMILIES[family]
    domain = names.split()[number]
    namespace = "fieldwork." + domain
    offset = number + 2
    mapping = {}
    if family == "invariant":
        model = f"""namespace {namespace};

id RackId;
value SlotCount(int units) validates {{
    require (self units >= 0) else NegativeSlots.
}};
value RackPhase = OPEN | SEALED;

aggregate Rack[RackId](SlotCount capacity, mut SlotCount occupied, mut RackPhase phase)
    validates {{
        require (self occupied units) <= (self capacity units) else RackOverCapacity.
    }}
    behavior {{
        modify void fill(SlotCount count) vernac {{
            require (self phase == RackPhase OPEN) else RackSealed.
            self occupied = count.
        }}
        modify void seal() vernac {{
            self phase = RackPhase SEALED.
        }}
        read int remaining() {{
            return (self capacity units) - (self occupied units).
        }}
    }}{' list Racks' if number % 2 == 0 else ''};

repository RackRepository for Rack {{}}
"""
        scenarios = {
            "fillsRack": [
                f"given rack = Rack(SlotCount({offset+4}), SlotCount(0), RackPhase.OPEN);",
                f"when rack.fill(SlotCount({offset}));",
                f"expect rack.occupied equals SlotCount({offset});",
            ],
            "rollsBackExcess": [
                f"given rack = Rack(SlotCount({offset+4}), SlotCount({offset}), RackPhase.OPEN);",
                f"when rack.fill(SlotCount({offset+5})) rejects RackOverCapacity;",
                f"expect rack.occupied equals SlotCount({offset});",
            ],
            "sealPreventsFill": [
                f"given rack = Rack(SlotCount({offset+4}), SlotCount(0), RackPhase.OPEN);",
                "when rack.seal();",
                f"when rack.fill(SlotCount({offset})) rejects RackSealed;",
                "expect rack.occupied equals SlotCount(0);",
            ],
            "rejectsNegativeSlots": ["expect SlotCount(-1) is invalid;"],
        }
        task = (
            "Model Rack keyed by RackId with fixed SlotCount capacity, mutable occupied count and mutable "
            "RackPhase (OPEN or SEALED). SlotCount has integer units and rejects negatives. Rack rejects a count above capacity "
            "as RackOverCapacity. fill replaces occupancy only while open, rejecting RackSealed otherwise. "
            "seal closes a rack and remaining reports free slots. Add RackRepository. "
            + (
                "Expose the Racks collection."
                if number % 2 == 0
                else "Keep the aggregate unlisted."
            )
        )
    else:
        model = source(seed, "main")
        model = re.sub(r"^namespace [\w.]+;", f"namespace {namespace};", model, count=1)
        scenarios = cases_from(source(seed, "test"))
        if family == "collection":
            mapping = {
                "Assembly": "Kit",
                "AssemblyId": "KitId",
                "Assemblies": "Kits",
                "AssemblyRepository": "KitRepository",
                "Component": "KitSupply",
                "ComponentId": "SupplyId",
                "Components": "KitSupplies",
                "BomMath": "KitMath",
                "PartNumber": "SupplyCode",
                "InstallComponent": "PackSupply",
            }
            model = model.replace(
                "for Assembly {}",
                """for Assembly {
    find Assemblies coveringTotal(TotalPieces minimum)
        where totalPieces >= :minimum order by totalPieces desc;
}""",
            )
            model = model.replace(
                "returns ComponentId\nuses AssemblyRepository assemblies",
                "returns (ComponentId supplyId, TotalPieces total)\nuses AssemblyRepository assemblies, BomMath math",
            )
            model = model.replace(
                "return component.id();",
                "return Result.of(component.id(), TotalPieces.of(self.math().sum(assembly)));",
            )
            scenarios["accumulatesTotals"] = [
                re.sub(
                    r"Amount\(([46])\)",
                    lambda match: f"Amount({offset + (match[1] == '6')})",
                    s,
                ).replace("== 10", f"== {2*offset+1}")
                for s in scenarios["accumulatesTotals"]
            ]
            task = (
                "Model SupplyCode, positive Amount(pieces), non-negative TotalPieces(pieces) and KitSupply[SupplyId] "
                "listed as KitSupplies. Kit[KitId] owns a mutable KitSupplies collection and cached TotalPieces. "
                "install appends a supply and updates the total. KitRepository.coveringTotal returns Kits "
                "at or above the minimum ordered by totalPieces descending. KitMath.sum recomputes "
                "the sum from the collection. PackSupply loads by id, creates and installs a supply, "
                "saves the kit and returns a compound result with supplyId and total recomputed by KitMath."
            )
        elif family == "query":
            mapping = {
                "Trail": "DirectoryEntry",
                "TrailId": "EntryId",
                "Trails": "DirectoryEntries",
                "TrailName": "EntryName",
                "LengthKm": "ListingWeight",
                "TrailStatus": "ListingPhase",
                "TrailRepository": "DirectoryRepository",
                "lengthKm": "weight",
                "alternateName": "alias",
            }
            model = model.replace(
                "TrailStatus status)", "mut TrailStatus status)", 1
            ).replace(
                "\n    list Trails;",
                """ behavior {
    modify void publish() vernac {
        require (self status == TrailStatus DRAFT) else NotDraft.
        self status = TrailStatus OPEN.
    }
} list Trails;""",
            )
            # Vary the query semantics, including which boundary is closed.
            if number % 2:
                model = model.replace(
                    "lengthKm >= :minimum and lengthKm < :maximum",
                    "lengthKm > :minimum and lengthKm <= :maximum",
                )
            model += """
value Publication = LISTED | HIDDEN;

service DirectoryPolicy behavior {
    public boolean isListed(Trail trail) java { return trail.status() == TrailStatus.OPEN; }
};

usecase PublishEntry(TrailId id) returns Publication uses TrailRepository entries, DirectoryPolicy policy behavior {
    execute java {
        var entry = self.entries().byId(id);
        entry.publish();
        self.entries().save(entry);
        return self.policy().isListed(entry) ? Publication.LISTED : Publication.HIDDEN;
    }
};
"""
            scenarios["publishesDraft"] = [
                f'given entry = Trail(TrailName("Primary"), TrailName("Alias"), LengthKm({offset}), TrailStatus.DRAFT);',
                "when entry.publish();",
                "expect entry.status equals TrailStatus.OPEN;",
                "when entry.publish() rejects NotDraft;",
            ]
            task = (
                "Model DirectoryEntry with id, a nonblank EntryName, optional alias, positive ListingWeight and "
                "mutable DRAFT/OPEN/CLOSED phase. publish moves DRAFT to OPEN and rejects repeated publication. "
                "List DirectoryEntries. Provide status equality sorted by name, a weight range sorted descending "
                f"({'exclusive lower, inclusive upper' if number % 2 else 'inclusive lower, exclusive upper'}), "
                "absent aliases sorted by name, and a weight lower bound applied only when its optional argument is "
                "present. Include uniquelyNamed with an optional result. DirectoryPolicy.isListed tests OPEN. "
                "PublishEntry loads, publishes and saves the entry before returning Publication LISTED or HIDDEN according to the policy."
            )
        elif family == "event":
            mapping = {
                "ParcelId": "SpecimenId",
                "Parcel": "Specimen",
                "Parcels": "Specimens",
                "ParcelScanned": "SpecimenTagged",
                "ParcelRepository": "SpecimenRepository",
                "ScanParcel": "TagSpecimen",
                "Station": "StationTag",
                "AuditScan": "ConfirmTag",
                "NotifyCustoms": "ArchiveTag",
            }
            if number % 2:
                model = model.split("\ndeferred listener")[0].rstrip() + "\n"
            scenarios["countsScans"][0] = scenarios["countsScans"][0].replace(
                "ScanCount(0)", f"ScanCount({offset})"
            )
            scenarios["countsScans"] = [
                s.replace("== 2", f"== {offset+2}") for s in scenarios["countsScans"]
            ]
            task = (
                "Create Specimen with a nonblank StationTag location and nonnegative scan count. scan updates "
                "location and increments the count, relocate only changes location. TagSpecimen loads and updates "
                "the specimen, saves it and emits recorded SpecimenTagged with its id and station. Add a synchronous "
                "ConfirmTag listener that reloads the specimen and stores the event location."
                + (
                    " Also include a deferred ArchiveTag listener that reapplies the location idempotently."
                    if number % 2 == 0
                    else ""
                )
            )
        elif family == "port":
            mapping = {
                "Celsius": "Reading",
                "TemperatureSensor": "ReadingProbe",
                "GreenhouseThermometer": "CalibratedProbe",
                "ReadTemperature": "ReadProbe",
            }
            model = model.replace(
                "greenhouse.sensor.offset-tenths", f"{namespace}.offset"
            )
            model = model.replace(
                "uses TemperatureSensor\n", "uses TemperatureSensor temperatureSensor\n"
            )
            model = model.replace(
                "uses TemperatureSensor, ReadoutPolicy",
                "uses TemperatureSensor temperatureSensor, ReadoutPolicy",
            )
            model = re.sub(
                r"int reading = \(int\).*?nextInt\(150, 350\);",
                f"int reading = {130+offset};",
                model,
                flags=re.S,
            )
            model += """
value ReadingBand = ABOVE_FREEZING | NOT_ABOVE_FREEZING;

service ReadoutPolicy behavior {
    public boolean aboveFreezing(Celsius reading) java { return reading.tenths() > 0; }
};

usecase ClassifyProbe() returns ReadingBand uses TemperatureSensor temperatureSensor, ReadoutPolicy policy behavior {
    execute java {
        return self.policy().aboveFreezing(self.temperatureSensor().current())
            ? ReadingBand.ABOVE_FREEZING : ReadingBand.NOT_ABOVE_FREEZING;
    }
};
"""
            task = (
                f"Provide Reading with integer tenths rejecting below -1000. ReadingProbe.current returns a raw "
                f"reading of {130+offset} plus the required integer property {namespace}.offset through CalibratedProbe. "
                "ReadProbe delegates to the port. ReadoutPolicy.aboveFreezing checks strictly above zero. "
                "ClassifyProbe passes the reading from the port into that policy and returns ABOVE_FREEZING or NOT_ABOVE_FREEZING as a ReadingBand."
            )
        elif family == "rest":
            mapping = {
                "Archive": "CatalogGateway",
                "ArchiveHttp": "CatalogHttp",
                "DocumentId": "CatalogId",
                "ShelfMark": "LocationTag",
                "ArchiveRejection": "CatalogRejection",
                "SEALED_DOCUMENT": "LOCKED_ENTRY",
            }
            model = model.replace("archive.base-url", f"{namespace}.base-url").replace(
                "/documents", "/entries"
            )
            model = model.replace(
                "response.attempts >= 2", f"response.attempts >= {offset}"
            )
            if number % 2:
                model = model.replace(
                    'then fail remote UNEXPECTED_STATUS "Purge conflict";',
                    'then fail local UNEXPECTED_STATUS "Purge conflict";',
                )
            model += """
usecase LocateEntry(DocumentId id) returns ShelfMark? uses Archive catalog behavior {
    execute java { return self.catalog().lookup(id); }
};
"""
            task = (
                "Model CatalogGateway lookup and purge, and LocateEntry delegating lookup. CatalogHttp has a URI "
                f"setting {namespace}.base-url. GET /entries/{{documentId}} binds id and maps Payload.shelfMark to "
                "optional LocationTag. Return absent on 404. Reject 422/SEALED as LOCKED_ENTRY and 409 with "
                f"missing nested reason as MISSING_REASON. Classify 429 when attempts >= {offset} as remote "
                "RATE_LIMITED, and 401 as local AUTHENTICATION. DELETE /entries on 409 must fail "
                + ("locally" if number % 2 else "remotely")
                + " as UNEXPECTED_STATUS. Other failures use the default."
            )
        else:
            mapping = {
                "Permit": "ReviewItem",
                "PermitId": "ReviewId",
                "Permits": "ReviewItems",
                "PermitCode": "ReviewCode",
                "PermitPermissions": "ReviewPermissions",
                "PermitRepository": "ReviewRepository",
                "ExportPermit": "ReleaseReview",
                "PermitExport": "ReviewRelease",
            }
            model = model.replace("role permits.export.", f"role {namespace}.")
            model = model.replace(
                "aggregate Permit[PermitId](PermitCode code) list Permits;",
                """value ReviewPhase = DRAFT | RELEASED;

aggregate Permit[PermitId](PermitCode code, mut ReviewPhase phase) behavior {
    modify void release() vernac {
        require (self phase == ReviewPhase DRAFT) else AlreadyReleased.
        self phase = ReviewPhase RELEASED.
    }
} list Permits;""",
            )
            model = model.replace(
                "execute {\n        return permitId.\n    }",
                """execute java {
        var item = self.permits().byId(permitId);
        item.release();
        self.permits().save(item);
        return permitId;
    }""",
            )
            if number % 2:
                model = model.replace("requires all", "requires any")
            scenarios["constructsPermit"][0] = scenarios["constructsPermit"][0].replace(
                '("P-2026-014"))', f'("R-{offset}"), ReviewPhase.DRAFT)'
            )
            scenarios["constructsPermit"][1] = scenarios["constructsPermit"][1].replace(
                "P-2026-014", f"R-{offset}"
            )
            scenarios["releasesOnce"] = [
                f'given permit = Permit(PermitCode("R-{offset}"), ReviewPhase.DRAFT);',
                "when permit.release();",
                "expect permit.phase equals ReviewPhase.RELEASED;",
                "when permit.release() rejects AlreadyReleased;",
            ]
            task = (
                "Define the ubiquitous-language term ReviewRelease, ReviewPermissions VIEW and EXPORT, and a "
                "ComplianceOfficer role granted both. Model ReviewItem with nonblank ReviewCode and phase "
                "DRAFT or RELEASED, with release allowed only from DRAFT. List ReviewItems and add ReviewRepository. "
                "ReleaseReview loads by id, releases, saves and returns the id. Require "
                + ("at least one of" if number % 2 else "both")
                + " VIEW and EXPORT on that item id."
            )
        model = replace_names(model, mapping)
        scenarios = {
            key: [replace_names(line, mapping) for line in lines]
            for key, lines in scenarios.items()
        }
    return (
        namespace,
        model,
        suite(namespace, "WorkspaceRules", scenarios),
        task,
        scenarios,
    )
