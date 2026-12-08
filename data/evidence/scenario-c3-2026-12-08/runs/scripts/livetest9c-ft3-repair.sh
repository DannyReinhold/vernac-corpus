#!/bin/sh
while ! grep -q DONE_FT3_REST /home/danny/vibe/vc-eval/out/live9b-ft3-short.log 2>/dev/null; do sleep 15; done
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft3-short.json --out /home/danny/vibe/vc-eval/out/live9c-ft3-short.jsonl --only ev-acc-042 ev-acc-046 ev-acc-047 ev-acc-048 > /home/danny/vibe/vc-eval/out/live9c-ft3-short.log 2>&1
echo DONE_FT3_REPAIR >> /home/danny/vibe/vc-eval/out/live9c-ft3-short.log
