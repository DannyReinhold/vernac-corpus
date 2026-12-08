set -e
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
export HF_HUB_OFFLINE=1
pip install -q jsonschema transformers jinja2 tiktoken > /tmp/pip1.log 2>&1
cd /workspace/vc-sft/repo/vernac-corpus-831e0610fa5c01e5adf62f09e9cc450c6830e608
echo ===VALIDATE===
python harness/validate.py
echo ===EXPORT===
rm -rf /workspace/vc-sft/export-fresh
python harness/export_sft.py --out /workspace/vc-sft/export-fresh | tail -1
echo ===CONVERT===
rm -rf /workspace/vc-sft/sft-chat-fresh
python harness/sft_converter.py --corpus . --export-dir /workspace/vc-sft/export-fresh --out /workspace/vc-sft/sft-chat-fresh > /workspace/vc-sft/logs/convert-fresh.log 2>&1
grep -o '"samples": [0-9]*' /workspace/vc-sft/sft-chat-fresh/report.json | head -8
echo ===PARITY===
python harness/test_bare_parity.py --sft-chat /workspace/vc-sft/sft-chat-fresh --short-context eval/contexts/short.md --tokenizer /workspace/vc-sft/models/qwen4-35b-a3b/tokenizer-compat > /workspace/vc-sft/dataset/bare-check-2.json 2>&1 && echo PARITY_OK || echo PARITY_FAILED
tail -3 /workspace/vc-sft/dataset/bare-check-2.json
echo ===SWAP===
rm -rf /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat-fresh /workspace/vc-sft/sft-chat
echo ===PRETOKENIZE===
cd /workspace/vc-sft
python3 pretokenize.py > logs/pretokenize2.log 2>&1 && tail -12 logs/pretokenize2.log || tail -20 logs/pretokenize2.log
echo PIPELINE_DONE > /workspace/vc-sft/logs/pipeline2.status