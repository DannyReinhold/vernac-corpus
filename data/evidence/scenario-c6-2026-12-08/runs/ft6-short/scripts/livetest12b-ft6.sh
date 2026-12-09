#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ft6short
pip install -q requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
python /home/danny/vibe/vc-main54/eval/runner.py \
  --eval-dir /home/danny/vibe/vc-main54/eval \
  --config /home/danny/vibe/vc-check/qwen4-ft6-short.json \
  --out /home/danny/vibe/vc-eval/out/live12b-ft6-short.jsonl \
  --repair-turns 1 --verification-evidence \
  --only ev-acc-026 ev-acc-027 ev-acc-028 ev-acc-029 ev-acc-030 ev-acc-031 ev-acc-032 ev-acc-033 ev-acc-034 ev-acc-035 ev-acc-036 ev-acc-037 ev-acc-038 ev-acc-039 ev-acc-040 ev-acc-041 ev-acc-042 ev-acc-043 ev-acc-044 ev-acc-045 ev-acc-046 ev-acc-047 ev-acc-048 ev-acc-049 ev-acc-050 \
  > /home/danny/vibe/vc-eval/out/live12b-ft6-short.log 2>&1
echo DONE_FT6 >> /home/danny/vibe/vc-eval/out/live12b-ft6-short.log
