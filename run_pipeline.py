#!/usr/bin/env python3
"""
CLI entry point for the Motif2Gene pipeline.

Usage examples:

  # Full pipeline (Bowtie2 + MEME + TOMTOM + reports):
  python run_pipeline.py \\
      --regions-fasta regions.fa \\
      --reference-fasta genome.fsa \\
      --gff annotations.gff \\
      --output-dir ./results \\
      --name my_analysis

  # Provide pre-computed MEME/TOMTOM outputs:
  python run_pipeline.py \\
      --run-mode skip_motifs \\
      --regions-fasta regions.fa \\
      --reference-fasta genome.fsa \\
      --gff annotations.gff \\
      --meme-txt meme_output/meme.txt \\
      --tomtom-tsv tomtom_output/tomtom.tsv \\
      --output-dir ./results \\
      --name my_analysis

  # Report only:
  python run_pipeline.py \\
      --run-mode report_only \\
      --meme-txt meme.txt \\
      --tomtom-tsv tomtom.tsv \\
      --nearest-genes-bed nearest_genes.bed \\
      --output-dir ./results \\
      --name my_analysis
"""
import json
import os
import sys
import argparse

from motif2gene.pipeline_config import PipelineConfig
from motif2gene.pipeline_core import run_pipeline


def _resolve_chrom_mapping(reference_fasta: str | None,
                           chrom_mapping_json: str | None,
                           yeast_chrom_mapping: bool) -> dict:
    """Match Streamlit behavior: use meta.json beside the reference, optional overrides."""
    chrom_mapping: dict = {}
    if reference_fasta:
        ref_dir = os.path.dirname(os.path.abspath(reference_fasta))
        meta_path = os.path.join(ref_dir, "meta.json")
        if os.path.isfile(meta_path):
            try:
                with open(meta_path, encoding="utf-8") as f:
                    meta = json.load(f)
                cm = meta.get("chrom_mapping")
                if isinstance(cm, dict):
                    chrom_mapping.update(cm)
                    if cm:
                        print(
                            f"[config] Loaded chrom_mapping from {meta_path} "
                            f"({len(cm)} entries)",
                            file=sys.stderr,
                        )
            except (OSError, json.JSONDecodeError) as exc:
                print(f"[config] Warning: could not read {meta_path}: {exc}", file=sys.stderr)

    if chrom_mapping_json:
        with open(chrom_mapping_json, encoding="utf-8") as f:
            extra = json.load(f)
        if not isinstance(extra, dict):
            raise SystemExit(f"--chrom-mapping-json must be a JSON object, got {type(extra)}")
        chrom_mapping.update(extra)
        print(
            f"[config] Applied --chrom-mapping-json ({len(extra)} top-level keys)",
            file=sys.stderr,
        )

    if yeast_chrom_mapping:
        from motif2gene.reference_store import YEAST_CHROM_MAPPING

        chrom_mapping = dict(YEAST_CHROM_MAPPING)
        print(
            "[config] Using built-in --yeast-chrom-mapping "
            f"({len(chrom_mapping)} entries)",
            file=sys.stderr,
        )

    return chrom_mapping


def main():
    ap = argparse.ArgumentParser(
        description="Motif2Gene (CLI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Required
    ap.add_argument("--name", default="analysis",
                    help="Analysis name (used for output folder).")
    ap.add_argument("--output-dir", default="output",
                    help="Output directory (default: ./output).")
    ap.add_argument("--run-mode", default="full",
                    choices=["full", "skip_motifs", "report_only"],
                    help="Pipeline run mode.")
    ap.add_argument("--organism", default="yeast",
                    help="Organism preset (default: yeast).")

    # Input files
    ap.add_argument("--regions-fasta", default=None,
                    help="Important regions FASTA file.")
    ap.add_argument("--reference-fasta", default=None,
                    help="Reference genome FASTA.")
    ap.add_argument("--gff", default=None,
                    help="Gene annotations GFF file.")

    # Optional pre-computed
    ap.add_argument("--meme-txt", default=None,
                    help="Path to meme.txt (MEME output).")
    ap.add_argument("--tomtom-tsv", default=None,
                    help="Path to tomtom.tsv (TOMTOM output).")
    ap.add_argument("--nearest-genes-bed", default=None,
                    help="Pre-computed nearest genes BED file.")
    ap.add_argument("--aligned-sam", default=None,
                    help="Pre-aligned SAM file (skips Bowtie2 alignment).")
    ap.add_argument("--jaspar-db", default=None,
                    help="JASPAR motif database in MEME format.")
    ap.add_argument(
        "--chrom-mapping-json",
        default=None,
        help="JSON object mapping alignment contig names to GFF seqids (merged into config).",
    )
    ap.add_argument(
        "--yeast-chrom-mapping",
        action="store_true",
        help=(
            "Use built-in S. cerevisiae accession→chr* map (same as UI checkbox). "
            "Overrides chrom_mapping from meta.json / --chrom-mapping-json."
        ),
    )
    ap.add_argument(
        "--paper-mode",
        action="store_true",
        help=(
            "Reproduce the published BIBM 2026 behaviour: primary genome location only, "
            "original region counting, no strand/location columns in FIMO reports "
            "(same as env M2G_LEGACY_PAPER_MODE=1). See CHANGELOG.md."
        ),
    )

    args = ap.parse_args()
    if args.paper_mode:
        os.environ["M2G_LEGACY_PAPER_MODE"] = "1"

    # Build output dir path
    out_dir = os.path.join(args.output_dir, args.name)

    chrom_mapping = _resolve_chrom_mapping(
        args.reference_fasta,
        args.chrom_mapping_json,
        args.yeast_chrom_mapping,
    )

    config = PipelineConfig(
        name=args.name,
        regions_fasta=args.regions_fasta,
        reference_fasta=args.reference_fasta,
        gff_file=args.gff,
        output_dir=out_dir,
        run_mode=args.run_mode,
        meme_txt=args.meme_txt,
        tomtom_tsv=args.tomtom_tsv,
        nearest_genes_bed=args.nearest_genes_bed,
        aligned_sam=args.aligned_sam,
        jaspar_db=args.jaspar_db,
        chrom_mapping=chrom_mapping,
    )

    errors = config.validate()
    if errors:
        print("Validation errors:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    def on_progress(step, total, message):
        print(f"[{step}/{total}] {message}")

    try:
        final_csv = run_pipeline(config, on_progress=on_progress)
        print(f"\nDone. Final report: {final_csv}")
    except RuntimeError as exc:
        print(f"\nPipeline failed: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
