#!/bin/sh
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq > /dev/null
apt-get install -y -qq python3 python3-pip > /dev/null 2>&1
pip3 install -q --break-system-packages requests > /dev/null 2>&1 || pip3 install -q requests > /dev/null 2>&1
python3 /w/vc-eval/gen_probe_config7.py
export VERNAC_JAVA=java
export VERNAC_TEST_CLASSPATH="/vlib/*:/vcx/*:/m2re/org/springframework/spring-test/7.0.10/spring-test-7.0.10.jar"
export OPENAI_API_KEY=$(grep OPENAI_API_KEY /w/vc-eval/secrets/vcft7.env | cut -d= -f2)
mkdir -p /w/vc-eval/results-4b-v7
cd /repo/eval
python3 probe_readiness.py --suite /repo/eval/evidence/learning-probes/suite.json --config /w/vc-eval/model-configs/qwen3-4b-v7-probes.json --out /w/vc-eval/results-4b-v7/probes-v7.jsonl
echo PROBES_DONE_4B_V7
