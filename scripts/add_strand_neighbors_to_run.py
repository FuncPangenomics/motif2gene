#!/usr/bin/env python3
"""Add alternative genome locations and the 4 strand-aware gene records to an EXISTING run.

For a finished run (aligned.bed, reference.bed, meme_output/, tomtom_output/,
optionally fimo_hits.bed + fimo_nearest_genes.bed) this writes:

  aligned_locations.bed                 primary + near-identical alternative locations
  strand_neighbors.csv                  one row per region location, 4 slots + ranks
  Region_Strand_Neighbors_Report.csv    MEME/TOMTOM per-region report + 4 slots
  integrated_report.txt                 regenerated (regions counted once; alt locations)
  tf_gene_mapping.txt, TF_Closest_Genes_Report.csv   regenerated the same way
  FIMO_<Qtag>_Closest_Genes_Report.csv / _Hit_Level_Report.csv   regenerated

Alternative locations come from a Bowtie2 -k pass. Give --regions-fasta (and
bowtie2 on PATH) to run it against RUN_DIR/bt2_index, or give --multi-sam if
you already have one. Without either, only the primary location is used.

The aggregate reports above are OVERWRITTEN. Use --keep-aggregates to leave them
(and only add the new files), or --paper-mode to regenerate them exactly as in
the published paper (primary location only, original counting). See CHANGELOG.md.

  python scripts/add_strand_neighbors_to_run.py RUN_DIR [RUN_DIR ...]
         [--regions-fasta FA] [--index-prefix PREFIX] [--multi-sam SAM] [--k 10]
         [--keep-aggregates] [--paper-mode]
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from motif2gene import (
    alt_locations, build_tf_closest_genes_report, fimo_known_motifs,
    interpret_meme_tomtom_genes, map_tomtom_tfs_to_genes, motif_instances, strand_neighbors,
)
from motif2gene.bowtie2_runner import align_multi
from motif2gene.reference_store import YEAST_CHROM_MAPPING


def process(run_dir: Path, name, chrom_mapping, regions_fasta, index_prefix, multi_sam, k,
            keep_aggregates=False, paper_mode=False) -> None:
    aligned = run_dir / "aligned.bed"
    ref = run_dir / "reference.bed"
    if not aligned.is_file() or not ref.is_file():
        print(f"[skip] {run_dir}: aligned.bed or reference.bed missing")
        return

    # 1. Alternative locations (never in paper mode)
    sam = Path(multi_sam) if multi_sam else None
    if paper_mode:
        sam = None
    elif sam is None and regions_fasta:
        prefix = Path(index_prefix) if index_prefix else run_dir / "bt2_index"
        if shutil.which("bowtie2") and (prefix.parent / (prefix.name + ".1.bt2")).is_file():
            sam = run_dir / "aligned_all.sam"
            align_multi(str(prefix), regions_fasta, str(sam), k=k)
        else:
            print(f"[warn] {run_dir.name}: bowtie2 or index {prefix} not found; primary location only")
    elif sam is None:
        print(f"[info] {run_dir.name}: no --regions-fasta/--multi-sam; primary location only")
    locations = run_dir / "aligned_locations.bed"
    alt_locations.run(str(aligned), str(sam) if sam else None, str(locations))

    # 2. Strand-aware neighbors per location
    strand_csv = run_dir / "strand_neighbors.csv"
    strand_neighbors.run(
        str(aligned), str(ref), str(strand_csv), chrom_mapping, locations_bed=str(locations)
    )

    # 3. MEME/TOMTOM reports
    meme = run_dir / "meme_output" / "meme.txt"
    tomtom = run_dir / "tomtom_output" / "tomtom.tsv"
    genes = run_dir / "nearest_genes.bed"
    integrated = run_dir / "integrated_report.txt"
    if meme.is_file() and tomtom.is_file() and genes.is_file():
        # integrated_report.txt is rewritten only if aggregates are not kept; otherwise write a copy.
        target = integrated if not keep_aggregates else run_dir / "integrated_report_all_locations.txt"
        interpret_meme_tomtom_genes.run(
            str(meme), str(tomtom), str(genes), str(target), name or run_dir.name,
            strand_csv=str(strand_csv),
            region_report_csv=str(run_dir / "Region_Strand_Neighbors_Report.csv"),
            legacy=paper_mode,
        )
        if not keep_aggregates:
            mapping = run_dir / "tf_gene_mapping.txt"
            map_tomtom_tfs_to_genes.run(
                str(tomtom), str(meme), str(integrated), str(mapping),
                genes_bed=str(genes), strand_csv=str(strand_csv), legacy=paper_mode,
            )
            build_tf_closest_genes_report.run(str(mapping), str(run_dir / "TF_Closest_Genes_Report.csv"))
    else:
        print(f"[info] {run_dir.name}: MEME/TOMTOM/nearest_genes missing; skipped MEME/TOMTOM reports")

    # 4. FIMO reports
    hits = run_dir / "fimo_hits.bed"
    near = run_dir / "fimo_nearest_genes.bed"
    hit_reports = glob.glob(str(run_dir / "FIMO_*_Hit_Level_Report.csv"))
    if hits.is_file() and near.is_file() and hit_reports:
        for hit_path in hit_reports:
            qtag = re.match(r"FIMO_(.+)_Hit_Level_Report\.csv", os.path.basename(hit_path)).group(1)
            agg_path = run_dir / f"FIMO_{qtag}_Closest_Genes_Report.csv"
            if keep_aggregates:
                agg_path = run_dir / f"FIMO_{qtag}_Closest_Genes_Report_all_locations.csv"
            n_agg, n_hit = fimo_known_motifs.build_reports(
                str(hits), str(near), str(agg_path), hit_path,
                strand_csv=str(strand_csv), reference_bed=str(ref),
                chrom_mapping=chrom_mapping, legacy=paper_mode,
            )
            print(f"[fimo] {qtag}: {n_agg} aggregate rows, {n_hit} hit-level rows"
                  + (" (paper mode)" if paper_mode else ""))
    else:
        print(f"[info] {run_dir.name}: no FIMO hit-level report to update")

    # 5. Motif-instance report (MEME sites + FIMO hits, neighbors of each instance)
    motif_instances.run(
        str(meme) if meme.is_file() else None,
        str(tomtom) if tomtom.is_file() else None,
        str(hits) if hits.is_file() else None,
        str(strand_csv), str(ref), str(run_dir / "Motif_Instance_Neighbors_Report.csv"),
        chrom_mapping,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dirs", nargs="+", type=Path)
    ap.add_argument("--name", default=None, help="Analysis name for the integrated report")
    ap.add_argument("--regions-fasta", default=None, help="Input regions FASTA (for the Bowtie2 -k pass)")
    ap.add_argument("--index-prefix", default=None, help="Bowtie2 index prefix (default RUN_DIR/bt2_index)")
    ap.add_argument("--multi-sam", default=None, help="Existing Bowtie2 -k SAM; skips the -k pass")
    ap.add_argument("--k", type=int, default=10, help="Max alignments per region for the -k pass")
    ap.add_argument("--keep-aggregates", action="store_true",
                    help="Do not overwrite the existing aggregate reports; write *_all_locations copies")
    ap.add_argument("--paper-mode", action="store_true",
                    help="Regenerate reports as in the published paper (see CHANGELOG.md)")
    args = ap.parse_args()
    for run_dir in args.run_dirs:
        process(run_dir, args.name, YEAST_CHROM_MAPPING, args.regions_fasta,
                args.index_prefix, args.multi_sam, args.k, args.keep_aggregates, args.paper_mode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
