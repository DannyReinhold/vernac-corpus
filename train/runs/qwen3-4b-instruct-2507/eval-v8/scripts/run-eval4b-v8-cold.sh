#!/bin/sh
set -e
mkdir -p /home/danny/vibe/vc-eval/results-4b-v8 /home/danny/vibe/vc-eval/tmp-ws-4b-v8
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
EVAL_DIR=/home/danny/vibe/vc-main8/eval
python $EVAL_DIR/runner.py \
  --eval-dir $EVAL_DIR \
  --config /home/danny/vibe/vc-eval/model-configs/qwen3-4b-v8-ft-short.json \
  --out /home/danny/vibe/vc-eval/results-4b-v8/qwen3-4b-v8-ft-cold.jsonl \
  --grounded-verification
echo EVAL_DONE_4B_V8_COLD
