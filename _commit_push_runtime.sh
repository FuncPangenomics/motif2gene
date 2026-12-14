#!/usr/bin/env bash
set -euo pipefail
cd "/c/Users/sriha/OneDrive/Documents/DIS_SPRING"

GIT_AUTHOR_NAME="Tejaswi Vemuri" \
GIT_AUTHOR_EMAIL="tejaswi.jammula@gmail.com" \
GIT_COMMITTER_NAME="Tejaswi Vemuri" \
GIT_COMMITTER_EMAIL="tejaswi.jammula@gmail.com" \
git commit -m "$(cat <<'EOF'
Add Motif2Gene runtime pipeline and app files.

Include Dockerized app, CLI pipeline modules, and batch-run scripts required to run the project while excluding analysis/report artifacts.
EOF
)"

git push -u origin main
git log --oneline --max-count=3
