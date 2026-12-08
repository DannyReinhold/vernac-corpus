# Eval v2: qwen3-4b-instruct-2507 LoRA-FT on corpus rev 54a5c0b5 (gen5)

Run date: 2026-12-08/09
Config: ft-short - fine-tuned model + short context (contexts/short.md, no vernac reference)
Corpus revision: 54a5c0b5f424205d48574e77f54b30826c9e1714 (gen5 pipeline: new hard-skill
training data for the thin skill families, improved runner with raw capture and
grounded verification)
Serving: vLLM 0.34.0 on RunPod pod vc-sft-a100-4b-v2 (A100 80GB, CA-MTL-3), merged LoRA
adapter run-4b-v2, model alias vc-ft-4b
Grading: objective via Vernac 1.0.0 ScenarioCli check/test in docker (no LLM judge),
runner with --grounded-verification

## Results
Total: 23/50 PASS (implementation 15/40, repair 4/5, verification 4/5)
vs. v1 (same model, older corpus): 16/50 -> +7 tickets, zero infrastructure errors

## Per skill
| skill | pass/total |
|---|---|
| vo-bounds | 7/7 |
| enum-lifecycle | 6/8 |
| aggregate-invariant | 5/6 |
| repository-queries | 3/4 |
| recorded-events | 0/4 |
| entity-collections | 1/5 |
| service-computation | 0/4 |
| port-adapter | 1/4 |
| rest-errors | 0/4 |
| permissions-roles | 0/4 |

## Interpretation
- vo-bounds and enum-lifecycle are now perfect (4/4 each, were 4/7 and 5/8 in v1);
  aggregate-invariant and repository-queries improved to 3/4.
- The new hard-skill training data mainly paid off in protocol competence
  (repair 1/5 -> 4/5, verification 2/5 -> 4/5, zero infra errors).
- Still 0/4: entity-collections, service-computation, recorded-events, rest-errors,
  permissions-roles. These families remain the thin-surface area for a 4B model;
  the corpus now contains drills for them, but the model still invents grammar there.
- Comparison on the same harness/tickets:
  - qwen4-35b-a3b BASE, full context: 3/51
  - qwen4-35b-a3b BASE, short context: 2/51
  - qwen3-4b-instruct-2507 FT v1, short context: 16/50
  - qwen3-4b-instruct-2507 FT v2 (this run), short context: 23/50

Raw data: results.jsonl (per-ticket grades), raw/ev-acc-*.json (per-ticket full
captures: prompt, system context, raw answer, daemon check/test outputs), report.txt.
Training metrics of this run: ../run2.json, ../loss-history-v2.txt, ../seq-stats-v2.json.
