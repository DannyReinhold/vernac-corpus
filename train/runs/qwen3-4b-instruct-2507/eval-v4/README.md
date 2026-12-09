# Eval v4: qwen3-4b-instruct-2507 LoRA-FT on corpus main d63ba6c0 (hard-skill curricula)

Run date: 2026-12-09
Config: ft-short - fine-tuned model + short context (contexts/short.md)
Corpus revision: d63ba6c0c43a0d1a540fda89fa22d0765cd85ea5 (verified hard-skill
implementation curricula: first-draft + benchmark completion + repair exercises
for entity/invariant/service/rest/authorization families; mix 975 train / 58 dev)
Serving: vLLM 0.34.0 on RunPod pod vc-sft-l40s-4b-v4 (L40S 48GB, 1.09 USD/h),
merged LoRA adapter run-4b-v4, model alias vc-ft-4b
Grading: objective via Vernac 1.0.0 ScenarioCli daemon (docker check/test), no LLM judge

## Results

- Cold (single attempt, --grounded-verification): **24/50 PASS** (impl 18/40, repair 4/5, verification 2/5), 0 infrastructure errors - new best for the 4B track
- Warm (persistent ScenarioCli MCP session per implementation/repair ticket, --repair-turns 1): **24/50 PASS** (first-attempt 24/50), 0 infrastructure errors
- Comparison: v1 16/50, v2 23/50, v3 22/50 (cold and warm)

### Per skill (across kinds)
Cold:
| skill | pass/total |
|---|---|
| vo-bounds | 6/7 |
| enum-lifecycle | 5/8 |
| aggregate-invariant | 5/6 |
| repository-queries | 4/4 |
| recorded-events | 0/4 |
| entity-collections | 0/5 |
| service-computation | 1/4 |
| port-adapter | 1/4 |
| rest-errors | 0/4 |
| permissions-roles | 2/4 |

Warm:
| skill | pass/total |
|---|---|
| vo-bounds | 6/7 |
| enum-lifecycle | 5/8 |
| aggregate-invariant | 4/6 |
| repository-queries | 4/4 |
| recorded-events | 0/4 |
| entity-collections | 0/5 |
| service-computation | 1/4 |
| port-adapter | 1/4 |
| rest-errors | 0/4 |
| permissions-roles | 3/4 |

### Cold vs warm differences (2 tickets, 1 up / 1 down)
- ev-acc-012 (aggregate-invariant): cold pass / warm fail
- ev-acc-037 (permissions-roles): cold fail / warm pass

### Warm repair turns
22 failed tickets attempted a repair with real daemon diagnostics; 0 conversions,
0 breakages (the daemon feedback was answered but did not flip any grade this time).

## Interpretation
- The hard-skill curricula worked exactly where they aimed:
  repository-queries 3/4 -> 4/4 (first perfect score), permissions-roles 0/4 -> 2/4
  (cold) / 3/4 (warm), service-computation 0/4 -> 1/4, aggregate-invariant 1/4 -> 3/4.
- Regressions: the verdict tickets 046-048 went 3/3 -> 0/3 (same false-invalid swing
  that ft5 showed; the verdict calibration moved again), enum-lifecycle 007 failed
  for the first time, port-adapter 2/4 -> 1/4.
- Recorded-events, entity-collections and rest-errors remain 0/4 in both modes.
- Warm mode: only 2 tickets differ from cold this time (v3: 6) - the smallest
  warm/cold divergence so far, i.e. grading is getting stable.
- ev-acc-049 (verification) produces very long generations; Cloudflare 524s occurred
  in both runs and were recovered by the runner's retry backoff (5 attempts).
  049/050 passed warm, 050 passed cold, 049 failed both (long-answer instability).

Raw data: raw/cold/ and raw/warm/ (per-ticket captures incl. repair attempts),
results-cold.jsonl, results-warm.jsonl. Training metrics: ../run4.json,
../loss-history-v4.txt, ../seq-stats-v4.json. Configs and scripts: configs/, scripts/.
