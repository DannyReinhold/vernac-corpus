# Paired Vernac fine-tuning benchmark

The historical Gen 5 launch scripts selected one-shot evaluation. The current
runner supports one warm recovery turn and the benchmark entry point enables
it explicitly. The frozen manifest and all 50 tickets remain the benchmark
input. Both arms use the manifest order, the short context, the exact existing
workspace files, greedy decoding, the same completion cap and the same Vernac
commands. A failed implementation or repair receives one diagnostic turn in
the same warm daemon session. Verification remains a one-shot decision with
independent daemon evidence.

Use one serving configuration per adapter. These configurations need the
same daemon commands and a `daemon.mcp_argv` argument array as described in
[Gen 5 warm daemon acceptance](round5.md#warm-daemon-acceptance). Set the API
keys through the configured environment variables. With both adapters served:

```sh
python eval/benchmark.py --config qwen3-ft.json --config qwen4-ft.json --out paired-ft
```

The benchmark writes the revision, fixed order and scores, plus raw evidence
in each arm directory. It reports first attempt and final pass separately.
Recovered is the count of eligible failed first attempts that passed after
feedback. Infrastructure errors are explicit and make the benchmark
incomplete. The 28 complex implementations, five repair tickets and five
verification tickets are visible as separate metrics. Verification reasons
remain available in the raw outputs for checking against the daemon.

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
has 664 train and 58 dev examples. The native Qwen3-4B-Instruct-2507 and
Qwen4 tokenizations have distinct hashes and the exact same chat split.
Other model templates must pass the preparation checks. Keep GPU/software
dependencies pinned per model. The generic trainer validates the tokenizer
and both tokenized splits before loading model weights.

The additional corpus pack contains 14 real compiler failures restored
against the existing scenario suites, 28 paired verification cases, and 14
diagnostic conversations. It uses independent Gen 6 training workspaces.
See [evidence and exact training manifests](../data/evidence/benchmark-recovery/).
