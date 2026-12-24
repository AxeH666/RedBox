#!/usr/bin/env bash
# Run inside the Runpod PyTorch container. Keep the weights on the mounted volume.
set -euo pipefail
umask 077
export HF_HOME=/workspace/redbox/hf
export VLLM_NO_USAGE_STATS=1
export OMP_NUM_THREADS=4
env_dir=/opt/redbox-vllm
if [[ ! -x "$env_dir/bin/python" ]]; then
  uv venv --python python3.12 "$env_dir"
fi
uv pip install --no-cache --python "$env_dir/bin/python" vllm==0.35.0
export PATH="$env_dir/bin:$PATH"
exec vllm serve QuantTrio/Qwen3.6-27B-AWQ \
  --revision 9b507bdc9afafb87b7898700cc2a591aa6639461 \
  --host 127.0.0.1 --port 8000 \
  --max-model-len 8192 --max-num-seqs 1 --gpu-memory-utilization 0.90 \
  --limit-mm-per-prompt '{"image":3,"video":0}' \
  --default-chat-template-kwargs '{"enable_thinking":false}' \
  --enforce-eager
