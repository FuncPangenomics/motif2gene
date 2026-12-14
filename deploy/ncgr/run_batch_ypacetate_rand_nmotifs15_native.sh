#!/usr/bin/env bash
# YPACETATE model + random-null batch on NCGR — matched to YPETHANOL (MEME_NMOTIFS=15).
# Same runner / seeds as deploy/ncgr/run_batch_ypethanol_native.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
RUNNER="${ROOT}/deploy/ncgr/run_on_ncgr_native.sh"
chmod +x "$RUNNER"
export MEME_NMOTIFS="${MEME_NMOTIFS:-15}"

echo "YPACETATE nmotifs15 batch start $(date -Is)"
"$RUNNER" YPACETATE_top200_FR_nmotifs15 YPACETATE_top200_FR.fa
"$RUNNER" YPACETATE_rand200_seed42_nmotifs15 YPACETATE_top200_FR_random200_seed42.fa
"$RUNNER" YPACETATE_rand200_seed137_nmotifs15 YPACETATE_top200_FR_random200_seed137.fa
"$RUNNER" YPACETATE_rand200_seed256_nmotifs15 YPACETATE_top200_FR_random200_seed256.fa
"$RUNNER" YPACETATE_rand200_seed999_nmotifs15 YPACETATE_top200_FR_random200_seed999.fa
"$RUNNER" YPACETATE_rand200_seed2026_nmotifs15 YPACETATE_top200_FR_random200_seed2026.fa
echo "YPACETATE nmotifs15 batch end $(date -Is)"
echo "All runs under ${ROOT}/data/output/"
