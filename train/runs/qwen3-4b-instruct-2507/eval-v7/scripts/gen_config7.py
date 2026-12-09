import json
cfg = {
  "context": "contexts/short.md",
  "base_url": "https://xgrd1df5d2bw14-19123.proxy.runpod.net/v1",
  "model": "vc-ft-4b",
  "api_key_env": "OPENAI_API_KEY",
  "temperature": 0.2,
  "max_tokens": 16384,
  "request_timeout_s": 600,
  "retries": 4,
  "retry_backoff_s": 5,
  "daemon": {
    "check": "docker run --rm -v /home/danny/vibe/vernac-1.0.0/vernac-1.0.0/lib:/vlib:ro -v /home/danny/vibe/vc-libs:/vcx:ro -v {ws}:/w -w /w eclipse-temurin:25-jdk java -cp \"/vlib/*:/vcx/*\" org.vernac.compiler.pipeline.ScenarioCli check /w domain",
    "test": "docker run --rm -v /home/danny/vibe/vernac-1.0.0/vernac-1.0.0/lib:/vlib:ro -v /home/danny/vibe/vc-libs:/vcx:ro -v {ws}:/w -w /w eclipse-temurin:25-jdk java -cp \"/vlib/*:/vcx/*\" org.vernac.compiler.pipeline.ScenarioCli test /w domain"
  },
  "api_key_file": "/home/danny/vibe/vc-eval/secrets/vcft7.env",
  "api_key_var": "OPENAI_API_KEY",
  "name": "qwen3-4b-v7-ft-short",
  "workspace_root": "/home/danny/vibe/vc-eval/tmp-ws-4b-v7"
}
with open("/home/danny/vibe/vc-eval/model-configs/qwen3-4b-v7-ft-short.json", "w") as f:
    json.dump(cfg, f, indent=2)
print("CONFIG7_WRITTEN")
