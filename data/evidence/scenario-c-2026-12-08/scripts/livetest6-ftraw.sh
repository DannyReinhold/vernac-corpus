#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-ftshort-raw /home/danny/vibe/vc-eval/tmp-ws-ftfull-raw
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft-short-raw.json --out /home/danny/vibe/vc-eval/out/live6-ft-short-raw.jsonl > /home/danny/vibe/vc-eval/out/live6-ft-short-raw.log 2>&1
echo DONE_FT_SHORT_RAW >> /home/danny/vibe/vc-eval/out/live6-ft-short-raw.log
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-ft-full-raw.json --out /home/danny/vibe/vc-eval/out/live6-ft-full-raw.jsonl > /home/danny/vibe/vc-eval/out/live6-ft-full-raw.log 2>&1
echo DONE_FT_FULL_RAW >> /home/danny/vibe/vc-eval/out/live6-ft-full-raw.log
