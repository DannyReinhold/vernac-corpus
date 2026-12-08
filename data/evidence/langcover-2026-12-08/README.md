# Language-coverage drill corpus (langcover, 2026-12-08)

187 BARE (short-context) exercise drills covering the full Vernac 1.0.0
language surface, generated programmatically and daemon-verified in bulk.

## Motivation

The ft2 evaluation (scenario-c2) showed that the adapter had learned the
protocol and the value/validates core, but failed on aggregate/behavior
syntax, repository predicates, and constructs that were thin or absent in
the training corpus (contained entities, pagination, inbound HTTP, unique
fields, id references, global aggregates, ports/adapters, DTO/mappings,
events/listeners, services, collections, multi-file models).

## Construction

- 23 families, 5-10 drills each, across 27 new domains disjoint from all
  previous training and eval namespaces (harbor, vineyard, apiary, tram,
  planetarium, greenhouse, observatory, archery, quarry, meadery,
  bellfoundry, terrarium, windfarm, hatchery, curling, marina, printshop,
  toymaker, sauna, glacier, rodeo, pigeon, allotment, bookmobile, forge,
  carnival, fernery).
- Every construct template was probed against the live Vernac 1.0.0
  ScenarioCli before mass generation; the probe workspaces are reproduced
  by the scripts in scripts/ (lcprobe* staged manually, lcprobe2/3 included).
- Composition matches the acceptance harness exactly: context.system =
  eval/contexts/short.md, context.user = ticket text (BARE / eval-short-v1).
- Answers are single JSON objects {"files": {path: content}}.

## Verification

Per family, all drills were placed in one workspace (disjoint namespaces)
and verified with the Vernac 1.0.0 ScenarioCli daemon (docker
eclipse-temurin:25-jdk, domain profile):
- model check: valid for all 23 families (see evidence-langcover/*.check.json)
- scenario test: 348 scenarios across the 21 testable families, all PASSED
  (see evidence-langcover/*.test.json)
- dto-patch-mapping and http-inbound-adapter are check-only families: their
  adapters declare Spring MVC wiring that the domain-profile test compile
  does not provide; the model check is the verification evidence.

## Files

- evidence-langcover/&lt;family&gt;.check.json / .test.json - daemon outputs
- manifest.json - drill inventory (families, files, scenario ids)
- sft-report.json - SFT converter gate report (187 samples, 0 failures)
- scripts/ - the exact generator used (lc_domains.py, gen_langcover*.py,
  lc_stamp.py); rerunning gen_langcover.py reproduces all record files

## Notes

- Scenario grammar findings baked into the drills: spaced unary chains in
  expect expressions ((x field intValue == n)), dotted calls in when
  (a.method(v)), dotted fixture constructors (Type(VO("x"))), no zero-arg
  behavior calls in expect, "is invalid/present/absent" (no "is valid"),
  empty collection fixture Colls(), reserved words (load, save, emit,
  match, select) must not be used as field names.
- Repository finds cannot order by the UUID id (only createdAt/scalars);
  paged queries require the trailing id asc sort key.
- Training data only. The frozen eval tickets are untouched.
