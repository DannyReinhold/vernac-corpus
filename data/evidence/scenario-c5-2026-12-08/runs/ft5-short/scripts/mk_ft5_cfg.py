import json
src = "/w/vc-check/qwen4-ft4-short.json"
dst = "/w/vc-check/qwen4-ft5-short.json"
c = json.load(open(src))
c["base_url"] = "https://irmm6spxb2zw0i-19123.proxy.runpod.net/v1"
c["name"] = "qwen4-ft5-short"
c["workspace_root"] = "/home/danny/vibe/vc-eval/tmp-ws-ft5short"
json.dump(c, open(dst, "w"), indent=2)
print("CFG_OK", c["base_url"], c["name"], c["workspace_root"])
