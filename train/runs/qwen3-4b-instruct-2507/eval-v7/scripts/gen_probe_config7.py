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
    "check": "java -cp \"/vlib/*:/vcx/*\" org.vernac.compiler.pipeline.ScenarioCli check {ws} domain",
    "test": "java -cp \"/vlib/*:/vcx/*\" org.vernac.compiler.pipeline.ScenarioCli test {ws} domain"
  },
  "behavior_gates": {
    "entity": "python3 /repo/eval/evidence/learning-probes/behavior_gate.py --case entity --workspace {ws}",
    "rest": "python3 /repo/eval/evidence/learning-probes/behavior_gate.py --case rest --workspace {ws}",
    "service": "python3 /repo/eval/evidence/learning-probes/behavior_gate.py --case service --workspace {ws}"
  },
  "api_key_file": "/w/vc-eval/secrets/vcft7.env",
  "api_key_var": "OPENAI_API_KEY",
  "name": "qwen3-4b-v7-probes",
  "workspace_root": "/tmp/probe-ws-v7"
}
with open("/w/vc-eval/model-configs/qwen3-4b-v7-probes.json", "w") as f:
    json.dump(cfg, f, indent=2)
print("PROBE_CONFIG_WRITTEN")
