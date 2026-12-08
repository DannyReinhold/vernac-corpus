set -e
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
export HF_HUB_OFFLINE=1
pip install -q jsonschema transformers 'jinja2>=3.1.6' tiktoken > /tmp/pip4.log 2>&1 || tail -5 /tmp/pip4.log
cd /workspace/vc-sft/repo/vernac-corpus-ad8416183536b58874648b980d2e661a882d7865
echo ===VALIDATE===
python harness/validate.py > /workspace/vc-sft/logs/validate4.log 2>&1 && echo VALIDATE_OK || (echo VALIDATE_FAILED; tail -20 /workspace/vc-sft/logs/validate4.log; exit 1)
echo ===EXPORT===
rm -rf /workspace/vc-sft/export-fresh
python harness/export_sft.py --out /workspace/vc-sft/export-fresh > /workspace/vc-sft/logs/export4.log 2>&1 && tail -3 /workspace/vc-sft/logs/export4.log
echo ===CONVERT===
rm -rf /workspace/vc-sft/sft-chat-fresh
python harness/sft_converter.py --corpus . --export-dir /workspace/vc-sft/export-fresh --out /workspace/vc-sft/sft-chat-fresh > /workspace/vc-sft/logs/convert4.log 2>&1
grep -o '"samples": [0-9]*' /workspace/vc-sft/sft-chat-fresh/report.json | head -12
echo ===PARITY===
python harness/test_bare_parity.py --sft-chat /workspace/vc-sft/sft-chat-fresh --short-context eval/contexts/short.md --tokenizer /workspace/vc-sft/models/qwen4-35b-a3b/tokenizer-compat > /workspace/vc-sft/dataset/bare-check-4.json 2>&1 && echo PARITY_OK || echo PARITY_FAILED
tail -2 /workspace/vc-sft/dataset/bare-check-4.json
echo ===SWAP===
rm -rf /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat /workspace/vc-sft/sft-chat-old
mv /workspace/vc-sft/sft-chat-fresh /workspace/vc-sft/sft-chat
echo ===PRETOKENIZE===
cd /workspace/vc-sft
python3 pretokenize.py > logs/pretokenize4.log 2>&1 && tail -3 logs/pretokenize4.log || tail -20 logs/pretokenize4.log
echo PIPELINE4_DONE > /workspace/vc-sft/logs/pipeline4.status
