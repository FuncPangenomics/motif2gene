#!/usr/bin/env bash
# Run YPETHANOL top-200 + all random null seeds on NCGR (no Docker).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
RUNNER="${ROOT}/deploy/ncgr/run_on_ncgr_native.sh"
chmod +x "$RUNNER"

"$RUNNER" YPETHANOL_top200_FR_nmotifs15 YPETHANOL_top200_FR.fa
"$RUNNER" YPETHANOL_rand200_seed42_nmotifs15 YPETHANOL_top200_FR_random200_seed42.fa
"$RUNNER" YPETHANOL_rand200_seed137_nmotifs15 YPETHANOL_top200_FR_random200_seed137.fa
"$RUNNER" YPETHANOL_rand200_seed256_nmotifs15 YPETHANOL_top200_FR_random200_seed256.fa
"$RUNNER" YPETHANOL_rand200_seed999_nmotifs15 YPETHANOL_top200_FR_random200_seed999.fa
"$RUNNER" YPETHANOL_rand200_seed2026_nmotifs15 YPETHANOL_top200_FR_random200_seed2026.fa

echo "All runs done under ${ROOT}/data/output/"
