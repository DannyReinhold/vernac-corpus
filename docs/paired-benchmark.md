# Paired Vernac fine-tuning benchmark

The historical Gen 5 launch scripts selected one-shot evaluation. The current
runner supports one warm recovery turn and the benchmark entry point enables
it explicitly. The frozen manifest and all 50 tickets remain the benchmark
input. Both arms use the manifest order, the short context, the exact existing
workspace files, greedy decoding, the same completion cap and the same Vernac
commands. A failed implementation or repair receives one diagnostic turn in
the same warm daemon session. Verification has two independently requested answers. The blind answer
feeds the historical score. The second answer receives actual daemon findings.

Use one serving configuration per adapter. These configurations need the
same daemon commands and a `daemon.mcp_argv` argument array as described in
[Gen 5 warm daemon acceptance](round5.md#warm-daemon-acceptance). Set the API
keys through the configured environment variables. With both adapters served:

```sh
python eval/benchmark.py \
  --config qwen3-ft.json --training-provenance run-4b/training-provenance.json \
  --config qwen4-ft.json --training-provenance run-35b/training-provenance.json \
  --protocol warm --out paired-ft
```

Use `--protocol one-shot` for a matched single-attempt comparison.
The manifests are checked before either model is queried. The chat
content and order hashes, trainer and renderer hashes, training recipe,
and optimizer step count must match. Tokenization and package versions
are recorded per arm. Associate each serving config with its actual
adapter and pin the serving image, model revision, chat template,
thinking mode and generation defaults in the serving deployment. The
benchmark cannot attest to what weights or server settings a remote
endpoint actually loaded. Daemon command hashes identify the invocations,
so pin their image and mounted Vernac artifacts as well.

Each direct runner invocation records its effective protocol next to
the JSONL. The paired entry point verifies that both protocol records
agree apart from the served model identifier. Publish the benchmark
metadata, both protocol records, scores and raw evidence together.

The benchmark writes the revision, fixed order and scores, plus raw evidence
in each arm directory. It reports first attempt and final pass separately.
Recovered is the count of eligible failed first attempts that passed after
feedback. Infrastructure errors are explicit and make the benchmark
incomplete. The 28 complex implementations, five repair tickets and five
verification tickets are visible as separate metrics. The evidence-assisted arm reports label accuracy and exact attribution of
path, line and diagnostic code separately. Root-cause prose remains available
for human review. The extra request does not contribute to historical or
recovery scores.

## Prepare comparable adapters

Run the CPU preparation with the native tokenizer for each model, setting
`MODEL_TOKENIZER` and using distinct fresh `PREP_OUT` paths.

```sh
bash training/pipeline5.sh
```

Both outputs must have byte-identical `input/mix.json` files. Alternatively,
render the same assembled chat files with another supported tokenizer:

```sh
python train/pretokenize.py --model-dir /path/to/target-tokenizer \
  --input /path/to/shared/input --dataset-dir /path/to/target-dataset
```

The renderer uses generation spans where the template provides them and
exact assistant character/token boundaries otherwise. It rejects ambiguous
spans, hash mismatches and sequences over the limit. The current shared mix
has 708 train and 58 dev examples. The native Qwen3-4B-Instruct-2507 and
Qwen4 tokenizations have distinct hashes and the exact same chat split.
Other model templates must pass the preparation checks. Keep GPU/software
dependencies pinned per model. The generic trainer validates the tokenizer
and both tokenized splits before loading model weights.

The additional corpus pack contains 14 real compiler failures restored
against the existing scenario suites, 28 paired verification cases, and 14
diagnostic conversations. It uses independent Gen 6 training workspaces.
See [evidence and exact training manifests](../data/evidence/benchmark-recovery/).

The follow-up pack adds eight repaired workspaces, their eight matching
feedback dialogues and 28 evidence-assisted verification targets. The
damaged workspaces cover a reserved parameter, a repository declaration
boundary, a malformed conjunction and an invariant that compares occupancy
to itself. All restoration targets passed their existing scenarios.

The focused mutation replays verify that the generated-code tests reject an
inclusive upper bound, a missing event emission and weakening ALL to ANY.
A separate replay removes a blank-code validation. The correct assertion
detects the defect, while a duplicate number-range assertion masks it.

```sh
python eval/test_grounded.py
python data/evidence/benchmark-recovery/check_distinct_assertion.py --classpath "$VERNAC_TEST_CLASSPATH"
python data/evidence/gen6/mutation_checks.py
```

The last command needs the same disposable PostgreSQL configuration as the
[Gen 6 generated-code replay](../data/evidence/gen6/).

## Verdict budget and unchanged repairs

The runner uses a separate completion cap for blind and evidence-assisted
verdicts. The default is 384 tokens, adjustable with
`--verdict-max-tokens` or `verdict_max_tokens` in a standalone runner
config. To replay a historical protocol for comparison, set this to the
historical implementation completion cap when that cap was used for every
ticket. The effective budget is recorded in the protocol artifact. Runs
with different verdict caps should be identified as distinct evaluation
profiles. Endpoints that return a length finish with no text are recorded
as truncated model answers, without another identical request. Raw
captures include the response metadata exposed by the endpoint.

A warm repair whose nonempty patch leaves the merged candidate file map
byte-identical is reported as an unchanged repair attempt. It remains
scored under the normal rules. This counter measures unchanged bytes,
not semantic equivalence, and is reported separately from successful
conversions and infrastructure errors.
