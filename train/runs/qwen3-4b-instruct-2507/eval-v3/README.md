# Eval v3: qwen3-4b-instruct-2507 LoRA-FT on corpus main 5e34add4 (cold + warm daemon)

Run date: 2026-12-09
Config: ft-short - fine-tuned model + short context (contexts/short.md)
Corpus revision: 5e34add45735de26efe574e0f433c3fc77420e04 (adds 30 verified first-draft
implementation tasks, aggregate identity collision recovery, Gen-6 cold-run fault
pattern recovery, grounded-verification training group; mix 815 train / 58 dev)
Serving: vLLM 0.34.0 on RunPod pod vc-sft-a40-4b-v3 (A40 48GB, EU-SE-1, 0.59 USD/h),
merged LoRA adapter run-4b-v3, model alias vc-ft-4b
Grading: objective via Vernac 1.0.0 ScenarioCli daemon (docker check/test), no LLM judge

## Results

- Cold (single attempt, --grounded-verification): **22/50 PASS** (impl 14/40, repair 4/5, verification 4/5), 0 infrastructure errors
- Warm (persistent ScenarioCli MCP session per implementation/repair ticket, --repair-turns 1): **22/50 PASS** (first-attempt 20/50), 0 infrastructure errors
- Comparison: v1 (pre-hard-skill corpus) 16/50, v2 (corpus 54a5c0b5) 23/50

### Per skill (across kinds)
Cold:
| skill | pass/total |
|---|---|
| vo-bounds | 7/7 |
| enum-lifecycle | 6/8 |
| aggregate-invariant | 3/6 |
| repository-queries | 3/4 |
| recorded-events | 0/4 |
| entity-collections | 1/5 |
| service-computation | 0/4 |
| port-adapter | 2/4 |
| rest-errors | 0/4 |
| permissions-roles | 0/4 |

Warm:
| skill | pass/total |
|---|---|
| vo-bounds | 7/7 |
| enum-lifecycle | 6/8 |
| aggregate-invariant | 2/6 |
| repository-queries | 3/4 |
| recorded-events | 1/4 |
| entity-collections | 1/5 |
| service-computation | 0/4 |
| port-adapter | 2/4 |
| rest-errors | 0/4 |
| permissions-roles | 0/4 |

### Cold vs warm differences (6 tickets, 3 up / 3 down)
- ev-acc-010 (aggregate-invariant): cold fail / warm pass
- ev-acc-011 (aggregate-invariant): cold pass / warm fail
- ev-acc-018 (recorded-events): cold fail / warm pass
- ev-acc-029 (port-adapter): cold pass / warm fail
- ev-acc-032 (port-adapter): cold fail / warm pass
- ev-acc-050 (aggregate-invariant): cold pass / warm fail

### Warm repair-turn conversions (2, zero breakages)
- ev-acc-010 (aggregate-invariant): fail -> pass (attempts: 2)
- ev-acc-032 (port-adapter): fail -> pass (attempts: 2)

## Interpretation
- Total is level with v2 (22 vs 23) but the composition moved: port-adapter improved
  (1/4 -> 2/4 impl, plus 032 via warm repair), recorded-events got its first impl pass
  (018, warm), aggregate-invariant regressed on implementation (3/4 -> 1/4; warm+repair
  recovered 010). vo-bounds and enum-lifecycle stay perfect in both modes.
- The hard-skill families entity-collections, service-computation, rest-errors and
  permissions-roles remain 0/4 in every mode: the new first-draft tasks and recovery
  drills did not yet close the gap for a 4B dense model.
- The warm daemon session did not lift the total (same as the ft6 observation on the
  35B), but the repair turns worked cleanly: 2 conversions, no ticket broken by
  attempting a repair. Warm grades flip 6 tickets total - per-ticket warm/cold
  disagreement is a stability signal, not noise-free measurement.
- Verification verdicts: 049 failed cold and warm (false-valid on a broken workspace);
  050 passed cold, failed warm.

Raw data: raw/cold/ and raw/warm/ (per-ticket captures: prompt, system context,
raw answer, attempts incl. repair turn, daemon check/test outputs), results-cold.jsonl,
results-warm.jsonl. Training metrics: ../run3.json, ../loss-history-v3.txt, ../seq-stats-v3.json.
Configs and scripts used: configs/, scripts/.
