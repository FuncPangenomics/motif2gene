#!/usr/bin/env bash
# Start Motif2Gene Streamlit on NCGR (use SSH tunnel to localhost:8501 from your laptop).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
export PIPELINE_OUTPUT="${PIPELINE_OUTPUT:-${ROOT}/data/output}"
export PIPELINE_DATA="${PIPELINE_DATA:-${ROOT}/data}"
export PATH="/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:${HOME}/.local/bin:/usr/bin:/bin"
PY="${PY:-/home/jm/sw/miniconda3/envs/memesuite/bin/python3}"

exec "$PY" -m streamlit run "$ROOT/app.py" \
  --server.port 8501 \
  --server.address 127.0.0.1 \
  --server.headless true
