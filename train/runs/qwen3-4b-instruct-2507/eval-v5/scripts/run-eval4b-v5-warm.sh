#!/bin/sh
set -e
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
EVAL_DIR=/home/danny/vibe/vc-main7/vernac-corpus-03645cc810dc7d8bb8c6f3df2ace7743387a61fe/eval
python $EVAL_DIR/runner.py \
  --eval-dir $EVAL_DIR \
  --config /home/danny/vibe/vc-eval/model-configs/qwen3-4b-v5-ft-warm.json \
  --out /home/danny/vibe/vc-eval/results-4b-v5/qwen3-4b-v5-ft-warm.jsonl \
  --warm --repair-turns 1 --grounded-verification
echo EVAL_DONE_4B_V5_WARM
