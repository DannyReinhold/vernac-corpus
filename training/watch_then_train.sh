while ! grep -q TMPFS_DONE /workspace/vc-sft/logs/tmpfs3.log 2>/dev/null; do sleep 20; done
rm -f /workspace/vc-sft/run/DONE
cd /workspace/vc-sft
sh train_launch.sh
