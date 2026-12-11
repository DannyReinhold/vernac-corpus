# Axiomant orchestration matrix — Qwen3-4B ft (adapter v8), FULL vs BARE context (2026-12-11)

First orchestration-level observation point for the fine-tuned 4B model (LoRA adapter v8,
sha256 f0dc6e7d…, corpus 4c08e002, qualified mix, v6 recipe): a full Axiomant worker run
(TEST_ENGINEER role) against the vernac-library-demo lending ticket, driven through the
Axiomant bench/matrix machinery — once with the regular FULL context bundle, once with the
BARE context variant (A127: `contextVariant` on Testbench/RunBenchConfig, suppressing the
"## Vernac project" section and the "## Vernac syntax reference" injection).

Goal was NOT a passing run (a 4B is not expected to pass def-v3-lending) but a reproducible
observation point for further finetuning and for Axiomant harness development.

## Setup

- Model: Qwen3-4B-Instruct-2507 + LoRA adapter v8 (merged at serve time), served by a minimal
  transformers OpenAI-compatible server (serve.py in this folder) on RunPod A40, ~14–30 tok/s,
  greedy/deterministic per bench config.
- Axiomant on prod02 at git-50b43df1 (A127 deployed, migration 20261213120000000 applied).
- TestDefinition: def-v3-lending (ceb6c3aa-5f36-423d-93a8-a159ece2fc0e), project
  d96fe90f (vernac-library-demo), repo https://git.rsas.de/rsas/vernac-library-demo.git,
  deterministic, maxTurns 64, bench window 16384 tokens.
- Benches: bench-ft4b-full (d8ccbf24) and bench-ft4b-bare (fb3f6b2f), both on
  runpod:vc-ft-4b-v8, 0-cost pricing (self-hosted).
- Matrix started sequentially (generation lock on the mini server, fair comparability).

## Results

| Run | Entry | Variant | Turns | Outcome |
| --- | --- | --- | --- | --- |
| be510a77 | f936d596 | FULL | 5 | DONE_DEVIATED / CANCELLED — PROVIDER_ERROR cascade |
| 43fa3c25 | 5b6e4cba | BARE | 9 | DONE_DEVIATED / CANCELLED — PROVIDER_ERROR cascade |

Neither run reached a verdict gate; both died on the same degeneration class (see below).
Context health: recall 0/3 (FULL) and 0/5 (BARE), no ceiling, util ~36% (FULL) vs ~26% (BARE).
A127 works as intended: BARE reduces the prompt from ~5852 to ~3796 tokens on turn 1 (~35%).

## Behavioral findings (the actual observation point)

1. **Tool-call discipline collapses after the exploration phase.** Turns 1–3 are clean in
   both variants (submit-estimate with a 12-turn plan, list-files, read-file). From turn 4 on,
   when the harness expects artifact writes, the model switches to prose and narrates the
   promised work instead of calling write-file ("The basis is empty. I will write the full
   test harness in one batched read-write turn." — verbatim identical in FULL and BARE).
2. **FULL degenerates immediately, BARE partially recovers.** FULL turn 5 (the reminder turn)
   degenerated into an 8192-token essay (270 s generation, no tool call). BARE answered the
   reminder with a real write-file call carrying lending.vernac content (turn 5), then
   fell into a deterministic prose↔write-file loop (turns 4/6/8 repeat the same 422-char
   prose verbatim), and finally degenerated the same way on turn 9 (8192 tokens, 271 s).
3. **The degeneration is deterministic.** Greedy decoding reproduced the identical 8192-token
   generation across retries; identical prose appears across both context variants.
4. **Neither variant ever reaches submit-verdict.** The failure mode is loss of turn-level
   protocol compliance under multi-turn orchestration pressure, not Vernac syntax (the model
   never got far enough to write checkable Vernac in this harness).

## Serving / harness lessons

- A 120 s model-call timeout in the Axiomant gateway cannot absorb an 8192-token degenerate
  reply at ~30 tok/s (270 s). Each degenerate turn therefore surfaces as PROVIDER_ERROR
  (HttpTimeoutException) instead of a graded turn. For future orchestration runs: serve with
  vLLM (>=100 tok/s) or cap max_tokens near the timeout budget.
- The mini server needed: jinja2>=3.1.6, transformers kernel trust workaround
  (USE_HUB_KERNELS=NO), explicit <tool_call{...}> parsing to OpenAI tool_calls, and a
  request log (reqlog/) to reconstruct exact prompts.
- Reminder turns after a prose turn are the specific trigger for the essay degeneration.

## Axiomant observations (backlog candidates)

- **Failed-job reconciliation gap**: after the runner job terminally FAILED (3 ×
  MODEL_ERROR_PROVIDER_ERROR), Run and MatrixEntry stayed RUNNING with no reconciliation;
  matrix-evaluate skips RUNNING entries ("pending runState=RUNNING"). The runs had to be
  terminated manually via `cli cancel`. A PROVIDER_ERROR path should fail-closed the run.
- A127 contextVariant plumbing worked end-to-end (DB default FULL, CLI flag, runner-side
  suppression verified via prompt sizes).

## Finetuning implications (Gen-9 candidates)

- Multi-turn protocol drills: prose-turn → reminder → correct tool-call contrast pairs,
  and long-horizon runs (10+ turns) that end in submit-verdict, in both FULL and BARE
  compositions. Current corpus is dominated by one-shot and short multiturn shapes; the
  reminder-turn situation is out of distribution.
- The model clearly transfers the *intention* (it plans the harness write) but not the
  *protocol* (call the tool) once the reply is expected to be long.

## Evidence in this folder

- `runs/matrix-evaluate-final.txt` — final matrix evaluation for both entries.
- `serve/serve.log`, `serve/serve.py` — serving log (gen lines with in/out/tools) and server.
- `raw/req-0001..0014.json` — full request captures (FULL: 0001–00005, BARE:
  0006–00014), each with the exact rendered prompt, tool schemas and sampling params.
- Cost: RunPod A40 0.59 $/h, ~0.9 h total ≈ 0.55 $ (both runs + serving + evidence copy).
