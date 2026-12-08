import json, os
base = {
  "base_url": "https://openrouter.ai/api/v1",
  "model": "qwen/qwen4-35b-a3b",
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
  "api_key_file": "/home/danny/vibe/vc-eval/secrets/openrouter.env",
  "api_key_var": "OPENROUTER_API_KEY"
}
os.makedirs('/v/live-configs', exist_ok=True)
for name, ctx, ws in (("qwen4-base-full", "contexts/full.md", "/home/danny/vibe/vc-eval/tmp-ws-full"),
                      ("qwen4-base-short", "contexts/short.md", "/home/danny/vibe/vc-eval/tmp-ws-short")):
    cfg = dict(base)
    cfg["name"] = name
    cfg["context"] = ctx
    cfg["workspace_root"] = ws
    p = f'/v/live-configs/{name}-16k.json'
    json.dump(cfg, open(p, 'w'), indent=2)
    print('wrote', p)
