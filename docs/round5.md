# Gen 5 training and acceptance

## Prepare and train

From a clean checkout, on a CPU machine with the existing Qwen tokenizer and
Python dependencies (Transformers and jsonschema):

```sh
export MODEL_TOKENIZER=/absolute/path/to/tokenizer-compat
export PREP_OUT=/absolute/path/to/new/gen5-prep
bash training/pipeline5.sh
```

Preparation uses only the declared group mix and assigns whole Gen 4 workspace
families by variant to train or dev. It supervises assistant-generation spans
from the actual template. A failed gate, invalid span, or oversized example
fails preparation. The checked preparation produced **566 train and 58 dev samples**, including
67 diagnostic recovery conversations across both splits. The result includes a
Git revision, split IDs and hashes. See the [verified mix](../data/evidence/gen5/mix.json).
The new diagnostic conversations carry an incorrect draft as context and
supervise only its small repair, using real compiler or scenario findings.
This includes 24 new red/green examples covering repository headers, port
configuration placement, event construction in Java bodies, and term blocks.

Stage and verify the base model and GPU dependencies on your GPU host, using
the environment notes in [the H200 guide](runpod-h200-setup.md). Copy the
checkout and prepared dataset to the host. Point the training command at the
same tokenizer and preparation directory.

```sh
export VERNAC_BASE=/absolute/path/to/staged/base
export TRAIN_OUT=/absolute/path/to/new/gen5-run
bash training/train_gen5.sh
```

The trainer checks input hashes, IDs, lengths and label masks before loading
the base weights. It copies the input manifests into the new run directory.
The serving script reads `VERNAC_BASE`, `VERNAC_ADAPTER` and `VCF_API_KEY`.

## Acceptance

Use a distinct results path for each run. With a configured serving endpoint
and real Vernac check/test commands:

```sh
python eval/runner.py --eval-dir eval --config my-config.json \
  --out results/gen5.jsonl --repair-turns 1 --verification-evidence
```

The result contains the first-attempt and final grades for the same ticket.
The recovery turn receives actual diagnostics and can return a one-file patch
over its own earlier answer. This runner uses the configured check/test
commands for each attempt. A full live Axiomant warm-daemon workflow is a
separate integration test.

Repair and verification prompts now include supplied workspace files. This
fixes missing context in the checked-in runner. Historical staged prompts
may differ. Repeat base or Gen 4 with the same settings for a paired
comparison. Use `--legacy-prompt` for exactly the stored ticket text. The
verification label score stays comparable as a metric. The optional
verification replay captures the actual daemon evidence for human review
of the diagnosis; it does not expose evidence or expected labels to the model.

## Warm daemon acceptance

Add a `daemon.mcp_argv` array pointing to the installed ScenarioCli, for example
`["java","-cp","/opt/vernac/lib/*:/opt/vernac/test-lib/*","org.vernac.compiler.pipeline.ScenarioCli","mcp","{ws}","domain"]`.
Pass `--warm --repair-turns 1` to the evaluator. Each implementation or repair
ticket keeps the same MCP session and workspace across attempts. It writes only
files whose bytes change and runs the complete scenario set for acceptance.
Verification continues to use the configured check/test commands. The
warm backend measures diagnostic recovery but does not launch Axiomant or
evaluate its orchestration layer.

The new worker reference records show the incremental tool sequence in a
real ScenarioCli MCP session, including overlay edits and targeted saved-state
verification. The final Axiomant `submit-verdict` call remains an authored
training target. Use [the PostgreSQL replay](../data/evidence/gen5/integration/)
to reproduce the executed checks for the two new implementation models.
