#!/usr/bin/env python3
"""
Pipeline orchestrator.

Calls each step as an imported Python function (no subprocess).
Supports a progress callback for the Streamlit UI.
"""
import csv
import json
import os
import traceback
from collections import Counter

from .pipeline_config import PipelineConfig


def run_pipeline(config: PipelineConfig, on_progress=None):
    """
    Run the Motif2Gene pipeline.

    Parameters
    ----------
    config : PipelineConfig
        Validated configuration with all paths and organism settings.
    on_progress : callable, optional
        on_progress(step_index, total_steps, message)  called before each step.

    Returns
    -------
    str  – path to the final CSV report.

    Raises
    ------
    RuntimeError  if any step fails.
    """
    # Ensure output directory exists
    os.makedirs(config.output_dir, exist_ok=True)

    # Build step list based on run_mode
    steps = _build_steps(config)
    total = len(steps)

    for i, (description, func) in enumerate(steps):
        if on_progress:
            on_progress(i, total, description)
        try:
            func()
        except Exception as exc:
            msg = f"Step {i + 1}/{total} failed ({description}): {exc}\n{traceback.format_exc()}"
            raise RuntimeError(msg) from exc

    if on_progress:
        on_progress(total, total, "Done")

    # Save the input regions count for future reference
    try:
        irc = _count_fasta_sequences(config.regions_fasta)
        if irc is not None:
            with open(os.path.join(config.output_dir, "_input_regions_count.txt"), "w") as f:
                f.write(str(irc))
    except Exception:
        pass

    # Collect and save run summary
    try:
        summary = collect_summary(config)
        summary_path = os.path.join(config.output_dir, "run_summary.json")
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"[summary] Saved {summary_path}")
    except Exception as exc:
        print(f"[summary] Warning: could not collect summary: {exc}")

    return config.final_csv


# ------------------------------------------------------------------
# Summary collection
# ------------------------------------------------------------------

def _count_fasta_sequences(fasta_path):
    """Count the number of sequences (>header lines) in a FASTA file."""
    if not fasta_path or not os.path.isfile(fasta_path):
        return None
    count = 0
    with open(fasta_path, "r") as f:
        for line in f:
            if line.startswith(">"):
                count += 1
    return count


def _count_aligned_regions(bed_path):
    """Count aligned regions from the aligned BED file (non-header lines)."""
    if not bed_path or not os.path.isfile(bed_path):
        return None
    count = 0
    with open(bed_path, "r") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            count += 1
    return count


def _count_gene_overlaps(nearest_genes_path):
    """Parse nearest_genes.bed to count regions with gene + overlap info."""
    if not nearest_genes_path or not os.path.isfile(nearest_genes_path):
        return None, None, None
    total = 0
    with_gene = 0
    with_overlap = 0
    with open(nearest_genes_path, "r") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            total += 1
            fields = line.strip().split("\t")
            # Column 9 = Gene_name, Column 13 = Overlap (Yes/No)
            gene_name = fields[9] if len(fields) > 9 else "."
            overlap = fields[13] if len(fields) > 13 else "No"
            if gene_name and gene_name != ".":
                with_gene += 1
            if overlap.strip().lower() == "yes":
                with_overlap += 1
    return total, with_gene, with_overlap


def _count_motifs(meme_txt_path):
    """Count motifs discovered in meme.txt."""
    if not meme_txt_path or not os.path.isfile(meme_txt_path):
        return None
    count = 0
    with open(meme_txt_path, "r") as f:
        for line in f:
            if line.startswith("MOTIF"):
                count += 1
    return count


def _count_tf_matches(tomtom_tsv_path):
    """Count unique TF matches from tomtom.tsv."""
    if not tomtom_tsv_path or not os.path.isfile(tomtom_tsv_path):
        return None
    unique_tfs = set()
    with open(tomtom_tsv_path, "r") as f:
        header = f.readline()
        if not header.startswith("Query_ID"):
            return 0
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.strip().split("\t")
            if len(fields) >= 2:
                unique_tfs.add(fields[1])  # Target_ID column
    return len(unique_tfs)


def _count_fimo_hits(fimo_tsv_path):
    """Count raw FIMO hits from fimo.tsv (excluding comments/header)."""
    if not fimo_tsv_path or not os.path.isfile(fimo_tsv_path):
        return None
    count = 0
    with open(fimo_tsv_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            if line.startswith("motif_id\t"):
                continue
            count += 1
    return count


def _count_unique_fimo_motifs(fimo_tsv_path):
    """Count unique known motifs hit by FIMO."""
    if not fimo_tsv_path or not os.path.isfile(fimo_tsv_path):
        return None
    motifs = set()
    with open(fimo_tsv_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            if line.startswith("motif_id\t"):
                continue
            fields = line.rstrip("\n").split("\t")
            if fields:
                motifs.add(fields[0])
    return len(motifs)


def _top_genes_from_csv(csv_path, top_n=5):
    """Get top genes by region count from the final CSV."""
    if not csv_path or not os.path.isfile(csv_path):
        return []
    gene_counts = Counter()
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            gene = row.get("Gene", "")
            rc = int(row.get("Region_Count", 0))
            if gene:
                gene_counts[gene] += rc
    return [g for g, _ in gene_counts.most_common(top_n)]


def collect_summary(config: PipelineConfig):
    """
    Collect pipeline run summary statistics by parsing output files.

    Works for all run modes and can also be called on existing runs.

    Returns
    -------
    dict with keys like total_input_regions, aligned_regions, etc.
    """
    summary = {"analysis_name": config.name, "run_mode": config.run_mode}

    # 1. Total input regions (from FASTA)
    summary["total_input_regions"] = _count_fasta_sequences(config.regions_fasta)

    # 2. Aligned regions (from aligned.bed)
    summary["aligned_regions"] = _count_aligned_regions(config.aligned_bed_path)

    # 3. Gene overlaps (from nearest_genes.bed)
    total_ng, with_gene, with_overlap = _count_gene_overlaps(config.nearest_genes_bed_path)
    summary["nearest_gene_regions"] = total_ng
    summary["regions_with_gene"] = with_gene
    summary["regions_with_overlap"] = with_overlap

    # 4. Motifs discovered (from meme.txt)
    summary["motifs_discovered"] = _count_motifs(config.meme_txt_path)

    # 5. Unique TF matches (from tomtom.tsv)
    summary["tf_matches"] = _count_tf_matches(config.tomtom_tsv_path)
    summary["fimo_hits"] = _count_fimo_hits(config.fimo_tsv_path)
    summary["fimo_unique_motifs"] = _count_unique_fimo_motifs(config.fimo_tsv_path)

    # 6. Top associated genes (from final CSV)
    summary["top_genes"] = _top_genes_from_csv(config.final_csv, top_n=5)

    # Compute alignment rate
    if summary["total_input_regions"] and summary["aligned_regions"] is not None:
        summary["alignment_pct"] = round(
            100.0 * summary["aligned_regions"] / summary["total_input_regions"], 1
        )
    else:
        summary["alignment_pct"] = None

    # Compute gene-overlap rate
    if summary["aligned_regions"] and summary["regions_with_overlap"] is not None:
        summary["gene_overlap_pct"] = round(
            100.0 * summary["regions_with_overlap"] / summary["aligned_regions"], 1
        )
    else:
        summary["gene_overlap_pct"] = None

    return summary


def collect_summary_from_dir(run_dir, analysis_name=""):
    """
    Collect summary stats from an existing run directory (without a config).

    Looks for standard output file names. Useful for runs that were done
    before summary collection was added.
    """
    def _find(fname):
        for root, _, files in os.walk(run_dir):
            if fname in files:
                return os.path.join(root, fname)
        return None

    summary = {"analysis_name": analysis_name or os.path.basename(run_dir),
               "run_mode": "unknown"}

    # Try to find saved input regions count
    irc_file = os.path.join(run_dir, "_input_regions_count.txt")
    if os.path.isfile(irc_file):
        try:
            with open(irc_file) as f:
                summary["total_input_regions"] = int(f.read().strip())
        except (ValueError, OSError):
            summary["total_input_regions"] = None
    else:
        summary["total_input_regions"] = None

    aligned_bed = _find("aligned.bed")
    summary["aligned_regions"] = _count_aligned_regions(aligned_bed)

    nearest_genes = _find("nearest_genes.bed")
    total_ng, with_gene, with_overlap = _count_gene_overlaps(nearest_genes)
    summary["nearest_gene_regions"] = total_ng
    summary["regions_with_gene"] = with_gene
    summary["regions_with_overlap"] = with_overlap

    meme_txt = _find("meme.txt")
    summary["motifs_discovered"] = _count_motifs(meme_txt)

    tomtom_tsv = _find("tomtom.tsv")
    summary["tf_matches"] = _count_tf_matches(tomtom_tsv)
    fimo_tsv = _find("fimo.tsv")
    summary["fimo_hits"] = _count_fimo_hits(fimo_tsv)
    summary["fimo_unique_motifs"] = _count_unique_fimo_motifs(fimo_tsv)

    final_csv = _find("TF_Closest_Genes_Report.csv")
    summary["top_genes"] = _top_genes_from_csv(final_csv, top_n=5)

    if summary["total_input_regions"] and summary["aligned_regions"] is not None:
        summary["alignment_pct"] = round(
            100.0 * summary["aligned_regions"] / summary["total_input_regions"], 1
        )
    else:
        summary["alignment_pct"] = None

    if summary["aligned_regions"] and summary["regions_with_overlap"] is not None:
        summary["gene_overlap_pct"] = round(
            100.0 * summary["regions_with_overlap"] / summary["aligned_regions"], 1
        )
    else:
        summary["gene_overlap_pct"] = None

    return summary


# ------------------------------------------------------------------
# Step builders
# ------------------------------------------------------------------

def _build_steps(cfg: PipelineConfig):
    """Return list of (description, callable) tuples based on run_mode."""
    steps = []

    if cfg.run_mode in ("full", "skip_motifs"):
        # 1. GFF -> BED
        steps.append(("Converting GFF to BED", lambda: _step_gff_to_bed(cfg)))
        # 2. Bowtie2 index + align
        steps.append(("Aligning with Bowtie2", lambda: _step_bowtie2(cfg)))
        # 3. SAM -> BED
        steps.append(("Converting SAM to BED", lambda: _step_sam_to_bed(cfg)))
        # 3b. Alternative genome locations (near-identical copies)
        steps.append(("Finding alternative genome locations", lambda: _step_alt_locations(cfg)))
        # 4. Nearest genes
        steps.append(("Finding nearest genes", lambda: _step_nearest_genes(cfg)))
        # 4b. Strand-aware neighbors (same/opposite x upstream/downstream)
        steps.append(("Finding strand-aware gene neighbors", lambda: _step_strand_neighbors(cfg)))
        # 5. Known motif branch with FIMO
        steps.append(("Running FIMO known-motif mapping", lambda: _step_fimo_known(cfg)))

    if cfg.run_mode == "full":
        # 6. MEME
        steps.append(("Running MEME motif discovery", lambda: _step_meme(cfg)))
        # 7. TOMTOM
        steps.append(("Running TOMTOM TF matching", lambda: _step_tomtom(cfg)))

    # 8-10. Report steps (all modes)
    steps.append(("Integrating MEME + TOMTOM + genes", lambda: _step_integrate(cfg)))
    steps.append(("Mapping TFs to genes", lambda: _step_map_tfs(cfg)))
    steps.append(("Building final CSV report", lambda: _step_final_csv(cfg)))

    return steps


# ------------------------------------------------------------------
# Individual steps
# ------------------------------------------------------------------

def _step_gff_to_bed(cfg: PipelineConfig):
    from .convert_gff2bed import convert_gff_to_bed
    ok = convert_gff_to_bed(cfg.gff_file, cfg.reference_bed)
    if not ok:
        raise RuntimeError("GFF to BED conversion failed.")


def _step_bowtie2(cfg: PipelineConfig):
    from .bowtie2_runner import build_index, align
    index_prefix = os.path.join(cfg.output_dir, "bt2_index")
    build_index(cfg.reference_fasta, index_prefix)
    align(index_prefix, cfg.regions_fasta, cfg.aligned_sam_path)


def _step_sam_to_bed(cfg: PipelineConfig):
    from .sam_to_bed import sam_to_bed
    ok = sam_to_bed(cfg.aligned_sam_path, cfg.aligned_bed_path)
    if not ok:
        raise RuntimeError("SAM to BED conversion failed.")


def _step_nearest_genes(cfg: PipelineConfig):
    from .bedtools_closest import run as bedtools_run
    bedtools_run(
        query_bed=cfg.aligned_bed_path,
        reference_bed=cfg.reference_bed,
        output_file=cfg.nearest_genes_bed_path,
        chrom_mapping=cfg.chrom_mapping,
    )


def _step_alt_locations(cfg: PipelineConfig):
    """Second Bowtie2 pass (-k) to find other near-identical genome locations.

    The primary alignment is not changed. If the -k pass cannot run, the
    pipeline continues with the primary location only.
    """
    from .alt_locations import run as locations_run
    from .bowtie2_runner import align_multi
    index_prefix = os.path.join(cfg.output_dir, "bt2_index")
    multi_sam = None
    if cfg.legacy_paper_mode:
        print("[alt-locations] paper-compatible mode: primary location only (no Bowtie2 -k pass).")
    else:
        try:
            align_multi(index_prefix, cfg.regions_fasta, cfg.aligned_all_sam_path)
            multi_sam = cfg.aligned_all_sam_path
        except Exception as exc:  # keep the run going with the primary alignment
            print(f"[alt-locations] Bowtie2 -k pass failed ({exc}); primary location only.")
    locations_run(cfg.aligned_bed_path, multi_sam, cfg.aligned_locations_path)


def _step_strand_neighbors(cfg: PipelineConfig):
    from .strand_neighbors import run as neighbors_run
    neighbors_run(
        query_bed=cfg.aligned_bed_path,
        reference_bed=cfg.reference_bed,
        output_csv=cfg.strand_neighbors_csv,
        chrom_mapping=cfg.chrom_mapping,
        locations_bed=cfg.aligned_locations_path,
    )


def _step_meme(cfg: PipelineConfig):
    from .meme_runner import run_meme
    run_meme(cfg.regions_fasta, cfg.meme_output_dir)


def _step_fimo_known(cfg: PipelineConfig):
    from .fimo_known_motifs import run as fimo_run
    fimo_run(cfg)


def _step_tomtom(cfg: PipelineConfig):
    from .meme_runner import run_tomtom
    os.makedirs(cfg.tomtom_output_dir, exist_ok=True)
    jaspar = cfg.jaspar_db  # may be None – runner handles default
    run_tomtom(cfg.meme_xml_path, jaspar, cfg.tomtom_output_dir)


def _step_integrate(cfg: PipelineConfig):
    from .interpret_meme_tomtom_genes import run as integrate_run
    integrate_run(
        meme_file=cfg.meme_txt_path,
        tomtom_file=cfg.tomtom_tsv_path,
        genes_file=cfg.nearest_genes_bed_path,
        output_file=cfg.integrated_report,
        phenotype=cfg.name,
        strand_csv=cfg.strand_neighbors_csv,
        region_report_csv=cfg.region_neighbors_report,
        legacy=cfg.legacy_paper_mode,
    )
    # Additional instance-level report; failure must not stop the pipeline.
    try:
        from .motif_instances import run as instances_run
        instances_run(
            cfg.meme_txt_path, cfg.tomtom_tsv_path, cfg.fimo_hits_bed_path,
            cfg.strand_neighbors_csv, cfg.reference_bed, cfg.motif_instance_report,
            cfg.chrom_mapping,
        )
    except Exception as exc:
        print(f"[motif-instances] report skipped: {exc}")


def _step_map_tfs(cfg: PipelineConfig):
    from .map_tomtom_tfs_to_genes import run as map_run
    map_run(
        tomtom_file=cfg.tomtom_tsv_path,
        meme_file=cfg.meme_txt_path,
        integrated_report=cfg.integrated_report,
        output_file=cfg.tf_gene_mapping_report,
        genes_bed=cfg.nearest_genes_bed_path,
        strand_csv=cfg.strand_neighbors_csv,
        legacy=cfg.legacy_paper_mode,
    )


def _step_final_csv(cfg: PipelineConfig):
    from .build_tf_closest_genes_report import run as csv_run
    csv_run(
        report_path=cfg.tf_gene_mapping_report,
        csv_out=cfg.final_csv,
    )
