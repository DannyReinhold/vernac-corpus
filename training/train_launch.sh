#!/bin/sh
set -x
export PIP_CACHE_DIR=/workspace/vc-sft/pipcache
export HF_HOME=/root/hfhome
export TRITON_CACHE_DIR=/root/.triton2
exec >> /workspace/vc-sft/logs/launcher.log 2>&1
echo "=== launcher start $(date -u +%FT%TZ)"
START=$(date +%s)
CAP_USD=${CAP_USD:-85}
RATE=${RATE:?rate required}
MAXLEN=${MAXLEN:?maxlen required}
mkdir -p /workspace/vc-sft/logs /workspace/vc-sft/run
rm -f /workspace/vc-sft/run/DONE
( while true; do
  E=$(($(date +%s) - START))
  C=$(awk "BEGIN{print $E*$RATE/3600}")
  if [ -f /workspace/vc-sft/run/DONE ]; then break; fi
  O=$(awk "BEGIN{print ($C > $CAP_USD) ? 1 : 0}")
  if [ "$O" = "1" ]; then
    echo "COSTCAP hit at $C USD" >> /workspace/vc-sft/logs/watch.log
    pkill -f train_lora.py; sleep 60; exit 0
  fi
  sleep 30
done ) &
WATCH=$!
if [ ! -f /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors ] && [ ! -L /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors ]; then
  mkdir -p /dev/shm/qwen4-35b-a3b
  cd /workspace/vc-sft/models/qwen4-35b-a3b
  for F in $(ls -A | grep -v '^model-'); do cp -r "$F" /dev/shm/qwen4-35b-a3b/; done
  if [ ! -f /root/model-00033-of-00033.safetensors ]; then
    cat model-00033-of-00033.safetensors > /root/model-00033-of-00033.safetensors
  fi
  rm -f /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors
  ln -s /root/model-00033-of-00033.safetensors /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors
  for i in $(seq 1 33); do
    F=$(printf 'model-%05d-of-00033.safetensors' $i)
    [ -f "$F" ] && cat "$F" > /dev/shm/qwen4-35b-a3b/"$F"
  done
fi
echo "tmpfs copy done $(date -u +%T)"
pip install -q -U triton transformers peft accelerate tiktoken jinja2 kernels 2>&1 | tail -1
cd /workspace/vc-sft
python3 /workspace/vc-sft/patch_kernels.py && python3 /workspace/vc-sft/ensure_kernels.py
export HF_HUB_OFFLINE=1
echo "=== train start $(date -u +%FT%TZ)" >> logs/train.log
python3 -u train_lora.py --base /dev/shm/qwen4-35b-a3b --tok /dev/shm/qwen4-35b-a3b/tokenizer-compat --max-len "$MAXLEN" >> logs/train.log 2>&1
RC=$?
echo "=== train exit $RC $(date -u +%FT%TZ)" >> logs/train.log
if [ "$RC" = "0" ]; then
  touch /workspace/vc-sft/run/DONE
  kill $WATCH 2>/dev/null
  sleep 5
  exit 0
else
  echo "=== TRAIN FAILED RC=$RC, staying alive for inspection ==="
  kill $WATCH 2>/dev/null
  sleep 3600
fi