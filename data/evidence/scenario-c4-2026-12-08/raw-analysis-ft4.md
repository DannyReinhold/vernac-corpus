# Quantitative failure analysis: ft4-short raw captures (Gen 4, 2026-12-08)

Basis: all 50 raw records (raw_answer + full daemon check/test outputs) under
raw/. Classification by first daemon diagnostic per ticket plus secondary
diagnostics; pass/fail from the run jsonl. All 50/50 answers parsed as the
one-shot JSON files protocol with correct namespaces.

## 1. Per-skill pass rates

| Skill (tickets) | Pass | Near-miss | Notes |
|---|---|---|---|
| vo-bounds (001-004, 042-043 repair) | 3/8 | 003 | 003: all 4 scenarios PASSED, one required scenario id paraphrased (rejectsBlankLockerCount vs rejectsBlankLockerCode). 042/043 repairs fail on construct placement |
| enum-lifecycle (005-008, 041/044 repair) | 4/8 | - | Block-1 sweep complete; repairs fail (041: '=' + '}' placement; 044: 'not' expecting present/absent/invalid in the RULES file) |
| aggregate-invariant (009-012, 045 repair) | 1/6 | 010 | 009 regressed (construct-boundary keyword, quarry/haulage line 13); 010 check valid, 2/3 scenarios PASSED, only acceptsSafeForce FAILED (semantic boundary); 011: 'rules' token at top level; 045: id-type model error (identity requires Vernac id type) |
| repository-queries (013-016) | 0/4 | - | every ticket: find-declaration grammar (missing 'for' / mismatched expecting 'for') |
| recorded-events (017-020) | 0/4 | - | 017/018: scenario_compilation_failed (generated Java broken by unmarked Java-style behavior bodies); 019: top-level '='; 020: 'emits' placement |
| entity-collections (021-024) | 0/4 | - | mixed: read/list placement (021, 023), ':' expecting 'for' (024), unmarked Java (022) |
| service-computation (025-028) | 0/4 | - | native service/usecase syntax (025: '(' expecting '{','java','implemented','vernac'; 028: list placement), 026: undeclared value type TotalGrams referenced by the service, 027: unmarked Java |
| port-adapter (029-032) | 0/4 | - | systematic: extraneous 'configuration', "missing '(' at 'uses'", "mismatched input 'int' expecting {'configuration','behavior','rest','mapping','schema'}" - all four fail at the SAME 2-3 grammar positions |
| rest-errors (033-036) | 0/4 | - | unmarked Java (033), view/response section tokens at top level (035, 036), nested-type body placement (034) |
| permissions-roles (037-040) | 0/4 | - | requires/permission/role grammar wrong in all four; 040 invents SQL-style role names (VIEW/RELEASE/RETURN as bare tokens) |
| repair (041-045) | 0/5 | - | all five fail at model check; the 43 gen4_repair drills were one-file isolated repairs, the eval repair tickets need coherent multi-construct files |
| verification (046-050) | 2/5 | 046-048 | still invalid-given-valid with invented root causes (3-7s answers); the 56 balanced verdict drills did NOT transfer to BARE context |

## 2. Error-class counts across the 40 failing tickets (multi-label, first + secondary diagnostics)

| Class | Tickets (primary) | Total hits |
|---|---|---|
| repository find-for grammar | 013, 014, 015, 016 | 9 (secondary: 021, 024, 037, 039, 040) |
| port/adapter configuration/uses grammar | 029, 030, 031, 032 | 11 (secondary: 023, 027, 035, 036, 043, ...) |
| top-level extraneous tokens (construct body not closed / misplaced) | 011, 019, 020, 025, 028, 041, 042, ... | 12 |
| construct body placement ('}', 'java', 'public', 'private' sets) | 009, 016, 021, 023, 027, 034, 037, 038, 039 | 7 |
| unmarked Java-style bodies | 022, 027, 033 | 3 |
| generated-Java compile failed | 017, 018 | 2 |
| permissions/role grammar | 037, 038, 039, 040 | 4 |
| native usecase/service syntax | 025 | 1 (+ 032, 037 secondary) |
| undeclared/unknown type in service | 026 | 1 |
| scenario-id naming (003), semantic boundary (010), verdict calibration (046-048) | - | 5 tickets |

Note: 'top-level extraneous' and 'construct body placement' overlap heavily;
both are the same root cause: the model does not close/segment multi-construct
bodies correctly once a repository/port/permission section (i.e. an uncovered
construct) appears in the ticket. Simple files (vo/enum/small aggregates) stay
clean.

## 3. Answer-size observation

- Average raw answer length: PASS 929 chars vs FAIL 1269 chars.
- Passing tickets never contain repository/port/permission/service sections.
- Every ticket that requires one of the 7 uncovered constructs fails, and the
  failure is usually IN the uncovered section, then cascades (top-level
  extraneous) into the rest of the file.

## 4. What this proves about the corpus

The failure is concentrated, not diffuse:
- 4+4+4 tickets fail at literally the same grammar position per domain
  (find-for, port-configuration/uses, permission/role grammar).
- The corpus's own repository examples use a pattern ('find SomeAggregates
  ofX(...) where ...') that does not match the daemon grammar the eval
  requires ('find ... for'): the model was trained toward the wrong form in
  this one area.
- The cascade class (top-level extraneous) is a symptom: once the model
  enters an unfamiliar section, body segmentation breaks for the WHOLE file.

## 5. Gen-5 drill plan (concrete)

Priority-ordered, same BARE format + daemon verification as gen4:

1. **repository-find-for pack (~20 drills)**: full repository blocks with the
   exact daemon grammar: find-many, find-one optional (find X?), optional
   parameters (X? p), 'when present', 'is absent', order by asc/desc,
   multi-finder repositories. New disjoint domains.
2. **port/adapter pack (~15)**: port with uses, adapter configuration
   section, behavior/rest/mapping/schema alternatives - mirror the exact
   expecting-sets from 029-032 diagnostics.
3. **permissions/roles pack (~15)**: permission types, roles, requires
   all/any inside usecases, no SQL-style role tokens - mirror 037-040.
4. **recorded events pack (~15)**: recorded event + emit placement in usecase
   bodies, synchronous/deferred listeners, NO Java-style bodies (contrast
   drills for 017/018 class).
5. **service/usecase native syntax pack (~15)**: service with value-typed
   parameters (all types declared!), compound results, native execute.
6. **entity collections pack (~15)**: entity in aggregate + list + read/modify
   placement, collection id types (045 class: identity requires Vernac id type).
7. **rest-errors pack (~10)**: view/response/rejection sections in daemon
   grammar (contrast: NOT Java).
8. **scenario-id exactness (~10)**: BARE drills where the ticket lists required
   scenario ids verbatim and the golden suite uses exactly those ids
   (003 class; also 044: present/absent/invalid forms in rules files).
9. **verdict recalibration BARE (~20, valid-heavy 2:1)**: valid workspaces
   that look suspicious (unfamiliar constructs that DO compile) so the model
   stops rejecting valid work; keep invalid cases with real diagnostics.
10. **repair composition transfer (~10)**: multi-construct repair tickets (not
   one-file isolated) to move repair 0/5.

Estimated total: ~145 drills. If Gen 5 lifts the 7 uncovered domains even to
50% (14 tickets) plus scenario-id/verdict/repair fixes (+4-6 realistic),
the ceiling of this corpus method is ~28-30/50.
