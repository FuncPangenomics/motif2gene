#!/usr/bin/env bash
# 200 GC-matched null sets, 200 regions each.
# High-stringency settings matching the published case studies:
#   meme -dna -mod zoops -nmotifs 1000 -evt 0.05 -minw 6 -maxw 20
#   tomtom against JASPAR2020_CORE_fungi_redundant
#
# Inputs:  data/matched_null_n200/input/setXXXX_seedN.fa
# Outputs: data/matched_null_n200/output/setXXXX_seedN/
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

export PATH="/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/home/jm/sw/miniconda3/bin:/usr/bin:/bin"
PY="/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
JASPAR="${JASPAR_DB:-/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme}"
REF_FA="${PWD}/data/references/Yeast/reference.fasta"
REF_GFF="${PWD}/data/references/Yeast/annotations.gff"
IN_DIR="${PWD}/data/matched_null_n200/input"
OUT_ROOT="${PWD}/data/matched_null_n200/output"
LOG_DIR="${PWD}/data/matched_null_n200/logs"
MAX_JOBS="${MAX_JOBS:-2}"
mkdir -p "$OUT_ROOT" "$LOG_DIR"

run_one() {
  local fasta="$1"
  local base
  base="$(basename "$fasta" .fa)"
  local out="${OUT_ROOT}/${base}"
  local plog="${LOG_DIR}/${base}.log"

  if [[ -f "${out}/run_summary.json" && -f "${out}/TF_Closest_Genes_Report.csv" ]]; then
    echo "[SKIP] already complete: $base"
    return 0
  fi

  echo "======== $(date -Is) START $base ========"
  rm -rf "$out"
  mkdir -p "$out"

  {
    echo "=== $(date -Is) MEME $base ==="
    /home/jm/meme/bin/meme "$fasta" \
      -dna -mod zoops -nmotifs 1000 -evt 0.05 -minw 6 -maxw 20 \
      -oc "${out}/meme_output"

    if [[ ! -s "${out}/meme_output/meme.txt" ]]; then
      echo "MEME did not write meme.txt"
      return 1
    fi
    local motifs
    motifs="$(grep -c '^MOTIF ' "${out}/meme_output/meme.txt" || true)"
    echo "motifs_passing_evt=${motifs}"
    if [[ "${motifs}" -eq 0 ]]; then
      echo "=== $(date -Is) no motif passed E-value 0.05; recording 0 TF matches ==="
      mkdir -p "${out}/tomtom_output"
      printf 'Query_ID\tTarget_ID\tOptimal_offset\tp-value\tE-value\tq-value\tOverlap\tQuery_consensus\tTarget_consensus\tOrientation\n' \
        > "${out}/tomtom_output/tomtom.tsv"
    else
      echo "=== $(date -Is) TOMTOM $base ==="
      /home/jm/meme/bin/tomtom -oc "${out}/tomtom_output" \
        "${out}/meme_output/meme.xml" "$JASPAR"
    fi

    echo "=== $(date -Is) skip_motifs $base ==="
    "$PY" run_pipeline.py \
      --run-mode skip_motifs \
      --name "$base" \
      --output-dir "$OUT_ROOT" \
      --regions-fasta "$fasta" \
      --reference-fasta "$REF_FA" \
      --gff "$REF_GFF" \
      --meme-txt "${out}/meme_output/meme.txt" \
      --tomtom-tsv "${out}/tomtom_output/tomtom.tsv" \
      --jaspar-db "$JASPAR"

    echo "=== $(date -Is) DONE $base ==="
  } >"$plog" 2>&1

  if [[ -f "${out}/TF_Closest_Genes_Report.csv" ]]; then
    echo "======== $(date -Is) FINISHED $base ========"
  else
    echo "======== $(date -Is) FAILED $base (see $plog) ========"
    return 1
  fi
}

echo "matched_null_n200 batch start $(date -Is) jobs=$MAX_JOBS"
shopt -s nullglob
if [[ -n "${ONLY_FASTA:-}" ]]; then
  fastas=( "$IN_DIR/$ONLY_FASTA" )
else
  fastas=( "$IN_DIR"/set*.fa )
fi
echo "fasta count: ${#fastas[@]}"
if [[ ${#fastas[@]} -eq 0 ]]; then
  echo "No FASTA files in $IN_DIR"
  exit 1
fi

for fasta in "${fastas[@]}"; do
  while (( $(jobs -rp | wc -l) >= MAX_JOBS )); do
    sleep 20
  done
  run_one "$fasta" &
done
wait
echo "matched_null_n200 batch end $(date -Is)"
