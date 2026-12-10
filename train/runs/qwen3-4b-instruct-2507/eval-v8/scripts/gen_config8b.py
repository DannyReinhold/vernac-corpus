import json, shutil
cfg = json.load(open("/w/vc-eval/model-configs/qwen3-4b-v7-ft-short.json"))
cfg["base_url"] = "https://bfugk3ym92jn72-19123.proxy.runpod.net/v1"
cfg["api_key_file"] = "/home/danny/vibe/vc-eval/secrets/vcft8.env"
cfg["name"] = "qwen3-4b-v8-ft-short"
cfg["workspace_root"] = "/home/danny/vibe/vc-eval/tmp-ws-4b-v8"
json.dump(cfg, open("/w/vc-eval/model-configs/qwen3-4b-v8-ft-short.json", "w"), indent=2)
shutil.copy("/w/vc-eval/secrets/vcft7.env", "/w/vc-eval/secrets/vcft8.env")
print("CONFIG8_WRITTEN")
