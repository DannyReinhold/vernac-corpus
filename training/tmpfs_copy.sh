mkdir -p /dev/shm/qwen4-35b-a3b
cd /workspace/vc-sft/models/qwen4-35b-a3b
ls -A | grep -v '^model-' | while read F; do cp -r "$F" /dev/shm/qwen4-35b-a3b/; done
if [ ! -f /root/model-00033-of-00033.safetensors ]; then
  cat model-00033-of-00033.safetensors > /root/model-00033-of-00033.safetensors
fi
rm -f /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors
ln -s /root/model-00033-of-00033.safetensors /dev/shm/qwen4-35b-a3b/model-00033-of-00033.safetensors
seq 1 32 | while read i; do
  F=$(printf 'model-%05d-of-00033.safetensors' $i)
  [ -f "$F" ] && cat "$F" > /dev/shm/qwen4-35b-a3b/"$F"
done
echo TMPFS_DONE
