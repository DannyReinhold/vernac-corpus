#!/bin/sh
mkdir -p /home/danny/vibe/vc-eval/tmp-ws-baseshort-raw /home/danny/vibe/vc-eval/tmp-ws-basefull-raw
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-base-short-raw.json --out /home/danny/vibe/vc-eval/out/live5-base-short-raw.jsonl > /home/danny/vibe/vc-eval/out/live5-base-short-raw.log 2>&1
echo DONE_BASE_SHORT_RAW >> /home/danny/vibe/vc-eval/out/live5-base-short-raw.log
python /home/danny/vibe/vc-eval/runner_new.py --eval-dir /home/danny/vibe/vc-eval/out/eval --config /home/danny/vibe/vc-check/qwen4-base-full-raw.json --out /home/danny/vibe/vc-eval/out/live5-base-full-raw.jsonl > /home/danny/vibe/vc-eval/out/live5-base-full-raw.log 2>&1
echo DONE_BASE_FULL_RAW >> /home/danny/vibe/vc-eval/out/live5-base-full-raw.log
