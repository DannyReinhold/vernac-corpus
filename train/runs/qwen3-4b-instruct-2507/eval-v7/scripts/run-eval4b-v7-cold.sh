#!/bin/sh
set -e
python /home/danny/vibe/vc-eval/gen_config7.py
mkdir -p /home/danny/vibe/vc-eval/results-4b-v7
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
EVAL_DIR=/home/danny/vibe/vc-main8/eval
python $EVAL_DIR/runner.py \
  --eval-dir $EVAL_DIR \
  --config /home/danny/vibe/vc-eval/model-configs/qwen3-4b-v7-ft-short.json \
  --out /home/danny/vibe/vc-eval/results-4b-v7/qwen3-4b-v7-ft-cold.jsonl \
  --grounded-verification
echo EVAL_DONE_4B_V7_COLD
