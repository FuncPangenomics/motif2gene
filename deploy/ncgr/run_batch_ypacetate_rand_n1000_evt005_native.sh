#!/usr/bin/env bash
# High-stringency Motif2Gene random-null batch for YPACETATE (5 seeds).
# Same settings as case studies / YPETHANOL null claim: MEME -nmotifs 1000 -evt 0.05.
#
# Usage (on NCGR, from Motif2Gene root):
#   nohup ./deploy/ncgr/run_batch_ypacetate_rand_n1000_evt005_native.sh > logs/batch_ypacetate_rand_n1000_evt005.log 2>&1 &
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

export PATH="/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/home/jm/sw/miniconda3/bin:/usr/bin:/bin"
PY="/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
JASPAR="${JASPAR_DB:-/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme}"
REF_FA="${PWD}/data/references/Yeast/reference.fasta"
REF_GFF="${PWD}/data/references/Yeast/annotations.gff"
REGIONS_DIR="${PWD}/data/input/regions"
OUT_ROOT="${PWD}/data/output"
LOG_DIR="${PWD}/logs"
mkdir -p "$LOG_DIR" "$OUT_ROOT"

SEEDS=(42 137 256 999 2026)

run_one() {
  local seed="$1"
  local fasta="${REGIONS_DIR}/YPACETATE_top200_FR_random200_seed${seed}.fa"
  local run="YPACETATE_rand200_seed${seed}_meme_n1000_evt005"
  local out="${OUT_ROOT}/${run}"
  local plog="${LOG_DIR}/${run}.log"

  if [[ ! -f "$fasta" ]]; then
    echo "[SKIP] missing fasta: $fasta"
    return 0
  fi

  if [[ -f "${out}/run_summary.json" && -f "${out}/TF_Closest_Genes_Report.csv" ]]; then
    echo "[SKIP] already complete: $run"
    return 0
  fi

  echo "======== $(date -Is) START $run ========"
  mkdir -p "$out"

  {
    echo "=== $(date -Is) MEME $run ==="
    /home/jm/meme/bin/meme "$fasta" \
      -dna -mod zoops -nmotifs 1000 -evt 0.05 -minw 6 -maxw 20 \
      -oc "${out}/meme_output"

    echo "=== $(date -Is) TOMTOM $run ==="
    /home/jm/meme/bin/tomtom -oc "${out}/tomtom_output" \
      "${out}/meme_output/meme.xml" "$JASPAR"

    echo "=== $(date -Is) skip_motifs pipeline $run ==="
    "$PY" run_pipeline.py \
      --run-mode skip_motifs \
      --name "$run" \
      --output-dir "$OUT_ROOT" \
      --regions-fasta "$fasta" \
      --reference-fasta "$REF_FA" \
      --gff "$REF_GFF" \
      --meme-txt "${out}/meme_output/meme.txt" \
      --tomtom-tsv "${out}/tomtom_output/tomtom.tsv" \
      --jaspar-db "$JASPAR"

    echo "=== $(date -Is) DONE $run ==="
    grep -c '^MOTIF ' "${out}/meme_output/meme.txt" || true
    cat "${out}/run_summary.json" || true
  } >"$plog" 2>&1

  echo "======== $(date -Is) FINISHED $run (log: $plog) ========"
}

echo "YPACETATE random-null batch start $(date -Is) n=${#SEEDS[@]}"
for seed in "${SEEDS[@]}"; do
  run_one "$seed" || {
    echo "[FAIL] seed $seed — continuing"
    continue
  }
done
echo "YPACETATE random-null batch end $(date -Is)"
