# Controlled next run

## What each split measures

- **Train** updates the model. Audit the loss-bearing tokens by task family
  and answer format, and inspect lineage counts as well as row counts.
- **Dev** selects checkpoints. This split is for development. It is not a
  deployment acceptance suite. The assembler quarantines dev records whose
  known lineage or exact namespace-normalized solution crosses into train.
  It writes the IDs to `input/split-qualification.json`. Structurally similar
  programs with renamed types or changed literals require a curator's review.
  Record common template or project lineage on derived examples using
  `lineage_id` or `implementation_id`.
- **The existing 50 tickets** are regression tasks. Their failure modes have
  informed the curriculum. Keep their scoring and historical run artifacts.
- **Release holdout** is a separately authored, private suite. Keep its tasks,
  fixtures, and results outside the corpus checkout until they are retired.
  Group by original project and solution template, not just namespace or row ID.
  Do not evaluate it after every data edit. Once a failure guides a change,
  retire that suite to regression and use a new unseen suite for release claims.

## Before renting a GPU

Run `training/pipeline5.sh` with the native tokenizer and inspect
`mix-audit.json`. It reports supervised tokens by family and answer format,
known origin counts, cross-split matches and unclassified records. In the
current baseline, 10 of the historical 58 dev records were quarantined
because four normalized solution shapes also occur in train. The 1,213
training examples are retained. The next checkpoint selection uses the
remaining 48 dev records. Its absolute loss is not directly comparable to
loss over the older dev mix.

The checked-in Qwen3 and Qwen4 retention baselines protect classified
families that account for at least 1% of supervised train tokens. Training
preparation fails if such a family's relative token share falls by more
than 15%. Compare within the same tokenizer. Use `BASELINE_MIX_AUDIT` if
the experiment adopts a different baseline or tokenizer. The thresholds
are corpus policy for this comparison, not model requirements.
Review the unclassified bucket before making claims about its coverage.

Retain a reproducible manifest, actual renderer and tokenizer identity,
and effective evaluation protocol. Choose checkpoints with Dev evidence.
Killer regressions in executable checks take precedence over a better
training loss when deciding whether to advance an adapter.

## Compare first drafts and recovery

For historical runs, pass the recorded JSONL files to
`eval/paired_results.py`:

```sh
python eval/paired_results.py --left path/to/previous.jsonl --right path/to/new.jsonl --descriptive
```

Omit `--descriptive` to require matching protocol sidecars and actual
ticket digests. Report gains and losses by ticket and skill and list
infrastructure failures as unscored. Separate blind verdicts, grounded
verdicts and repair conversions. Keep the completion token limits
identical for a claim about a new adapter, and record any deliberate
differences as distinct settings.

`eval/benchmark.py` supports these controlled comparisons:

- `--comparison matched-model` preserves the check for identical training
  mix and recipe when comparing models trained under matched conditions.
- `--comparison adapter-progress` permits different adapter snapshots or
  the base. Give each serving config the same explicit `base_revision`.
  Pass the matching training-provenance JSON for each adapter and the
  literal `base` as provenance for an unmodified base arm. Provenance is
  operator-attested, especially for serving aliases.
- `--context-profile both --protocol one-shot` measures each arm with
  and without the same frozen reference. Use the same verdict cap.
- `--protocol cold-repair` and `--protocol warm` both allow one repair;
  only the latter retains the MCP session. To isolate grading behavior
  from sampling, use `eval/replay_captures.py --raw <raw-directory>
  --config <grader-config> --out <new-jsonl>`. It grades identical
  captured candidate maps in cold and warm execution without an endpoint.

## Before promoting a model

`eval/probe_readiness.py` runs an independent suite from an external
JSON file. Use [the public calibration](../eval/evidence/readiness/public-calibration.json)
as an authoring template only. It demonstrates the three information
levels for the *same* behavior: `bounded` has the enclosing declarations,
`scaffold` has supporting files, and `free` starts empty. Diagnose failures
with the existing adapter before adding more examples. Keep the three
scores separate; they are not independent samples.

Each case declares independent test files, expected full scenario IDs,
two acceptable reference designs and a plausible wrong design. The
preflight runs both correct solutions and every level's reference, and
requires a wrong solution to fail a behavior assertion after reaching
the test stage. These tests are overlaid by the grader. Only the task,
starting files and editable paths are sent to the model. Source maps
and transcript output from a private suite stay private.

For event, REST and authorization release cases, declare a
`behavior_gate` and map it to an operator-controlled command in
`behavior_gates` in the runner config. The command receives the workspace
through `{ws}`. It must compile and exercise generated behavior and
return 0 for pass, 1 for a behavioral mismatch, or another code for
infrastructure failure. Check event payload and listener effects, real
adapter responses, and allow/deny paths with skipped writes. Run model
outputs in the same isolated grading environment used by the existing
runner. Never treat model-authored checks as the release oracle.

```sh
python eval/probe_readiness.py --suite /private/release.json --config grader.json --preflight
python eval/probe_readiness.py --suite /private/release.json --config serving.json --levels free --out private-results.jsonl
```

No public calibration result establishes blind readiness. Author and
review the private cases before a candidate release, using independent
domains that have not supplied training examples.

## Next experiment: focused 4B mix

Use the previous base revision and LoRA recipe. The single intended training
change is `TRAIN_MIX_PROFILE=focused`. Rebuild on the CPU with the native
Qwen3 tokenizer. Expect **1,199 train / 48 dev**. The qualified reference
profile remains available via `TRAIN_MIX_PROFILE=qualified`.

The focused profile removes 14 standalone repair samples whose supervised
file patch is already present in its diagnostic dialogue. The affected
examples are for collections, REST and services. It preserves those
dialogues, the newer compound-result repair variants, all complete first
drafts and the dev set. The corpus files stay intact. The prep manifest
records the choice and each removed/retained pair. The Qwen3 supervised
train budget is 374,722 tokens, down from 379,916. Both tokenizer-specific
retention audits pass. This is a relative reweighting, with no synthetic
duplicates or extra training targets.

### Evaluation order

1. Archive the finished adapter to persistent storage and test the
   copy before shutting down the training pod. See the command below.
2. Run the same 50 cold SHORT regression tickets as v6, with temperature
   0.2, 16,384 tokens for implementation, 384 for verdicts, one attempt
   and grounded verification. Check the protocol sidecar. This comparison
   is descriptive because v6 is available only as recorded results.
3. Run all three levels of the [public learning probes](../eval/evidence/learning-probes/README.md)
   with the new adapter. Record the first failed stage for each level.
   This adds nine model requests. Do not mix the scores into regression.
4. Save the raw outputs, configs, split and token audit, adapter receipt
   and paired report. Keep this archive for a same-process comparison
   against the next adapter. Keep the private release suite untouched.

### Verify the persistent adapter copy

Use the actual shared mount outside the RunPod's local writable disk.
Record the immutable base model revision used for the run.

```sh
python train/archive_adapter.py --run "$RUN_DIRECTORY" \
    --storage "$PERSISTENT_ADAPTER_ROOT" --label qwen3-4b-v7 \
    --base-revision "$BASE_REVISION"
```

The archive is staged and verified before publishing the directory. It
contains the selected unmerged adapter, tokenizer files saved with it,
training provenance and available split/audit artifacts. Save the receipt
with the run records. Keep the two newest verified archives. Remove any
older one only after verifying that both newer archives are independently
readable outside their original pods. The archive helper never deletes
existing backups.

### Handoff for the runner operator

> Run the next Qwen3-4B-Instruct-2507 LoRA experiment from this revision.
> Prepare data with `TRAIN_MIX_PROFILE=focused training/pipeline5.sh`
> and the native Qwen3 tokenizer. The required environment variables are
> `MODEL_TOKENIZER` and `PREP_OUT`. Verify 1,199 train / 48 dev and a
> clean retention audit before training. Use the same base revision,
> seed and LoRA recipe as v6. Archive the selected adapter with
> `train/archive_adapter.py` to persistent storage and save its receipt.
> Run the matching 50 cold SHORT regression tickets, then the nine
> public probe attempts at the three levels. Save the raw and per-ticket
> outcomes and report regression gains/losses plus the first failed stage
> of each probe. Leave the private release suite untouched. Do not start
> a warm run or another training run for this experiment.
