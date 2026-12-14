#!/usr/bin/env bash
# Fix Streamlit UI deps on NCGR (KVM CPU without x86_v2 — modern pip numpy wheels fail).
set -euo pipefail
PY="${PY:-/home/jm/sw/miniconda3/envs/memesuite/bin/python3}"

echo "Using: $PY"
"$PY" -m pip uninstall -y numpy pandas plotly networkx streamlit 2>/dev/null || true

# NumPy 1.26 manylinux wheels use older CPU baseline; 2.x defaults to x86_v2.
"$PY" -m pip install --user \
  'numpy==1.26.4' \
  'pandas>=2.0,<2.3' \
  'plotly>=5.18' \
  'networkx>=3.2' \
  'streamlit>=1.30' \
  'requests>=2.31'

"$PY" -c 'import numpy, pandas, streamlit, plotly, networkx; print("ok", numpy.__version__, pandas.__version__, streamlit.__version__)'
