#!/usr/bin/env bash
# High-stringency Motif2Gene batch for all 35 top-200 phenotypes on NCGR.
# MEME: -nmotifs 1000 -evt 0.05 -mod zoops -minw 6 -maxw 20
# Then TOMTOM + skip_motifs (alignment, gene map, FIMO q<=0.01, reports).
# Optional: FIMO_P1E4=1 also builds exploratory p<=1e-4 reports.
#
# Usage (on NCGR, from Motif2Gene root):
#   nohup ./deploy/ncgr/run_batch_35_n1000_evt005_native.sh > logs/batch_35_n1000_evt005.log 2>&1 &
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

FIMO_P1E4="${FIMO_P1E4:-1}"
PTHRESH="1e-4"

PHENOS=(
  YPD14 YPD40 YPD42 YPD6AU
  YPDBENOMYL200 YPDBENOMYL500
  YPDCHX05 YPDCHX1
  YPDDMSO YPDETOH YPDFLUCONAZOLE
  YPDFORMAMIDE4 YPDFORMAMIDE5
  YPDHU YPDKCL2M YPDLICL250MM YPDMV
  YPDNACL15M YPDNACL1M YPDNYSTATIN YPDSDS
  YPDANISO10 YPDANISO20 YPDANISO50
  YPACETATE
  YPDCAFEIN40 YPDCAFEIN50 YPDCUSO410MM YPDSODIUMMETAARSENITE
  YPETHANOL
  YPGALACTOSE YPGLYCEROL YPRIBOSE YPSORBITOL YPXYLOSE
)

run_one() {
  local pheno="$1"
  local fasta="${REGIONS_DIR}/${pheno}_top200_FR.fa"
  local run="${pheno}_meme_n1000_evt005"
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

    if [[ "$FIMO_P1E4" == "1" ]]; then
      echo "=== $(date -Is) FIMO p<=1e-4 $run ==="
      local fimo_dir="${out}/fimo_p1e4_output"
      /home/jm/meme/bin/fimo --oc "$fimo_dir" --thresh "$PTHRESH" "$JASPAR" "$fasta"
      "$PY" - <<PY
from motif2gene.fimo_known_motifs import (
    _load_aligned_regions, _read_fimo_rows, _write_fimo_hits_bed,
    _build_final_csv, _build_hit_level_csv,
)
from motif2gene.bedtools_closest import run as bedtools_run

run = "${out}"
aligned_bed = f"{run}/aligned.bed"
fimo_tsv = f"{run}/fimo_p1e4_output/fimo.tsv"
hits_bed = f"{run}/fimo_p1e4_hits.bed"
ref_bed = f"{run}/reference.bed"
nearest_bed = f"{run}/fimo_p1e4_nearest_genes.bed"
agg_csv = f"{run}/FIMO_P1e4_Closest_Genes_Report.csv"
hit_csv = f"{run}/FIMO_P1e4_Hit_Level_Report.csv"

aligned = _load_aligned_regions(aligned_bed)
rows = _read_fimo_rows(fimo_tsv)
_write_fimo_hits_bed(rows, aligned, hits_bed)
bedtools_run(hits_bed, ref_bed, nearest_bed)
_build_final_csv(nearest_bed, rows, agg_csv)
_build_hit_level_csv(nearest_bed, rows, hit_csv)
print("wrote", agg_csv, hit_csv)
PY
    fi

    echo "=== $(date -Is) DONE $run ==="
    grep -c '^MOTIF ' "${out}/meme_output/meme.txt" || true
    ls -lh "${out}/run_summary.json" "${out}/TF_Closest_Genes_Report.csv" || true
    cat "${out}/run_summary.json" || true
  } >"$plog" 2>&1

  echo "======== $(date -Is) FINISHED $run (log: $plog) ========"
}

echo "Batch start $(date -Is) root=$ROOT n=${#PHENOS[@]} FIMO_P1E4=$FIMO_P1E4"
for pheno in "${PHENOS[@]}"; do
  run_one "$pheno" || {
    echo "[FAIL] $pheno — continuing"
    continue
  }
done
echo "Batch end $(date -Is)"
