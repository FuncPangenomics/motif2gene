#!/usr/bin/env bash
# Run YPETHANOL top-200 + all random seeds on NCGR (from project root).
set -euo pipefail
cd "$(dirname "$0")/../.."
COMPOSE="docker compose -f docker-compose.yml -f deploy/ncgr/docker-compose.ncgr.yml"
REF_FA="/app/data/references/Yeast/reference.fasta"
REF_GFF="/app/data/references/Yeast/annotations.gff"
IN="/batch/input/regions"

runs=(
  "YPETHANOL_top200_FR_nmotifs15:${IN}/YPETHANOL_top200_FR.fa"
  "YPETHANOL_rand200_seed42_nmotifs15:${IN}/YPETHANOL_top200_FR_random200_seed42.fa"
  "YPETHANOL_rand200_seed137_nmotifs15:${IN}/YPETHANOL_top200_FR_random200_seed137.fa"
  "YPETHANOL_rand200_seed256_nmotifs15:${IN}/YPETHANOL_top200_FR_random200_seed256.fa"
  "YPETHANOL_rand200_seed999_nmotifs15:${IN}/YPETHANOL_top200_FR_random200_seed999.fa"
  "YPETHANOL_rand200_seed2026_nmotifs15:${IN}/YPETHANOL_top200_FR_random200_seed2026.fa"
)

for entry in "${runs[@]}"; do
  name="${entry%%:*}"
  fa="${entry#*:}"
  echo "========== $name =========="
  $COMPOSE run --rm motif2gene python run_pipeline.py \
    --regions-fasta "$fa" \
    --reference-fasta "$REF_FA" \
    --gff "$REF_GFF" \
    --output-dir /app/output \
    --name "$name"
done
echo "All runs done. Output under data/output/"
