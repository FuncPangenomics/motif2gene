#!/usr/bin/env bash
# Motif2Gene on NCGR skylight (no Docker). Usage:
#   ./deploy/ncgr/run_on_ncgr_native.sh [run_name] [regions_fasta_basename]
# Example:
#   ./deploy/ncgr/run_on_ncgr_native.sh YPETHANOL_rand200_seed42_nmotifs15 YPETHANOL_top200_FR_random200_seed42.fa
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

export PATH="/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/home/jm/sw/miniconda3/bin:/usr/bin:/bin"
PY="/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
JASPAR="${JASPAR_DB:-/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme}"
export PIPELINE_OUTPUT="${PWD}/data/output"
export PIPELINE_DATA="${PWD}/data"
export MEME_NMOTIFS="${MEME_NMOTIFS:-15}"

RUN_NAME="${1:-YPETHANOL_top200_FR_nmotifs15}"
REGIONS="${2:-YPETHANOL_top200_FR.fa}"
REF_FA="${PWD}/data/references/Yeast/reference.fasta"
REF_GFF="${PWD}/data/references/Yeast/annotations.gff"
IN="${PWD}/data/input/regions/${REGIONS}"

"$PY" run_pipeline.py \
  --regions-fasta "$IN" \
  --reference-fasta "$REF_FA" \
  --gff "$REF_GFF" \
  --jaspar-db "$JASPAR" \
  --output-dir "$PIPELINE_OUTPUT" \
  --name "$RUN_NAME"

echo "Done: $PIPELINE_OUTPUT/$RUN_NAME/TF_Closest_Genes_Report.csv"
