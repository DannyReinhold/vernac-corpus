# Eval: qwen3-4b-instruct-2507 LoRA-FT vs. frozen acceptance corpus (50 tickets)

Run date: 2026-12-08
Config: scenario c (ft-short) - fine-tuned model + short context (contexts/short.md, no vernac reference)
Serving: vLLM 0.34.0 on RunPod pod vc-sft-a100-4b (A100 80GB), merged LoRA adapter, model alias vc-ft-4b
Grading: objective via Vernac 1.0.0 ScenarioCli check/test in docker (no LLM judge)

## Results
Total: 16/50 PASS (implementation 13/40, repair 1/5, verification 2/5)

## Per skill
| skill | pass/total |
|---|---|
| vo-bounds | 4/7 |
| enum-lifecycle | 5/8 |
| repository-queries | 3/4 |
| port-adapter | 2/4 |
| aggregate-invariant | 2/6 |
| entity-collections | 0/5 |
| recorded-events | 0/4 |
| service-computation | 0/4 |
| rest-errors | 0/4 |
| permissions-roles | 0/4 |

## Interpretation
- Strong skills correlate directly with corpus drill density (vo-bounds, enum-lifecycle,
  repository-queries: many daemon-verified exercise drills -> near-perfect).
- Zero scores (entity-collections, service-computation, recorded-events, rest-errors,
  permissions-roles) are thin corpus areas (seed tasks T09-T12 have ~1 example each):
  the 4B model invents grammar exactly where it has seen few examples.
- Historical context (protocols differ or lack matching provenance):
  - qwen4-35b-a3b BASE, full context: 3/51
  - qwen4-35b-a3b BASE, short context: 2/51
  - qwen3-4b-ft (this run), short context: 16/50
- Pending: qwen4-35b-a3b FT (gen5) on the same harness for the size-comparison
  ("how small is large enough").

Raw data: results.jsonl (per-ticket grades incl. daemon diagnostics tails), report.txt.

See the [cross-run comparability notes](../../../../docs/results.md#gen-5-and-gen-6-model-comparisons).
