#!/usr/bin/env python3
"""Pipeline configuration dataclass and validation."""
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PipelineConfig:
    """Holds all paths and settings needed to run the Motif2Gene pipeline."""

    # Required inputs
    name: str = "analysis"
    regions_fasta: Optional[str] = None
    reference_fasta: Optional[str] = None
    gff_file: Optional[str] = None
    output_dir: str = "output"

    # Run mode: "full" | "skip_motifs" | "report_only"
    run_mode: str = "full"

    # Optional pre-computed inputs (depending on run_mode)
    meme_txt: Optional[str] = None
    tomtom_tsv: Optional[str] = None
    aligned_sam: Optional[str] = None
    nearest_genes_bed: Optional[str] = None
    jaspar_db: Optional[str] = None

    # Paper-compatible mode (default off; env M2G_LEGACY_PAPER_MODE=1 turns it on).
    # Reproduces the published BIBM 2026 behaviour: one genome location per region
    # (no Bowtie2 -k pass), original region parsing (each region listed 3x per motif in
    # meme.txt is NOT de-duplicated), and no strand/location columns in the FIMO reports.
    # See CHANGELOG.md.
    legacy_paper_mode: bool = field(
        default_factory=lambda: os.environ.get("M2G_LEGACY_PAPER_MODE", "").strip().lower()
        in ("1", "true", "yes", "on")
    )

    # Chromosome name mapping (e.g. NCBI accession -> chrI).
    # Only needed when the FASTA and GFF use different naming conventions.
    # Empty dict = no mapping needed (most organisms).
    chrom_mapping: dict = field(default_factory=dict)

    # ------------------------------------------------------------------
    def validate(self) -> list:
        """Return a list of error strings. Empty list means valid."""
        errors = []

        if self.run_mode not in ("full", "skip_motifs", "report_only"):
            errors.append(f"Invalid run_mode: {self.run_mode}")

        if self.run_mode in ("full", "skip_motifs"):
            if not self.regions_fasta:
                errors.append("regions_fasta is required.")
            elif not os.path.isfile(self.regions_fasta):
                errors.append(f"regions_fasta not found: {self.regions_fasta}")

            if not self.reference_fasta:
                errors.append("reference_fasta is required.")
            elif not os.path.isfile(self.reference_fasta):
                errors.append(f"reference_fasta not found: {self.reference_fasta}")

            if not self.gff_file:
                errors.append("gff_file is required.")
            elif not os.path.isfile(self.gff_file):
                errors.append(f"gff_file not found: {self.gff_file}")

        if self.run_mode == "skip_motifs":
            if not self.meme_txt:
                errors.append("meme_txt is required when run_mode is 'skip_motifs'.")
            elif not os.path.isfile(self.meme_txt):
                errors.append(f"meme_txt not found: {self.meme_txt}")
            if not self.tomtom_tsv:
                errors.append("tomtom_tsv is required when run_mode is 'skip_motifs'.")
            elif not os.path.isfile(self.tomtom_tsv):
                errors.append(f"tomtom_tsv not found: {self.tomtom_tsv}")

        if self.run_mode == "report_only":
            if not self.meme_txt:
                errors.append("meme_txt is required when run_mode is 'report_only'.")
            elif not os.path.isfile(self.meme_txt):
                errors.append(f"meme_txt not found: {self.meme_txt}")
            if not self.tomtom_tsv:
                errors.append("tomtom_tsv is required when run_mode is 'report_only'.")
            elif not os.path.isfile(self.tomtom_tsv):
                errors.append(f"tomtom_tsv not found: {self.tomtom_tsv}")
            if not self.nearest_genes_bed:
                errors.append("nearest_genes_bed is required when run_mode is 'report_only'.")
            elif not os.path.isfile(self.nearest_genes_bed):
                errors.append(f"nearest_genes_bed not found: {self.nearest_genes_bed}")

        return errors

    # ------------------------------------------------------------------
    def out(self, filename: str) -> str:
        return os.path.join(self.output_dir, filename)

    @property
    def reference_bed(self) -> str:
        return self.out("reference.bed")

    @property
    def aligned_sam_path(self) -> str:
        return self.aligned_sam or self.out("aligned.sam")

    @property
    def aligned_bed_path(self) -> str:
        return self.out("aligned.bed")

    @property
    def coordinates_tsv(self) -> str:
        return self.out("coordinates.tsv")

    @property
    def nearest_genes_bed_path(self) -> str:
        return self.nearest_genes_bed or self.out("nearest_genes.bed")

    @property
    def aligned_all_sam_path(self) -> str:
        """Bowtie2 -k pass: up to k alignments per region."""
        return self.out("aligned_all.sam")

    @property
    def aligned_locations_path(self) -> str:
        """Primary + near-identical alternative genome locations per region."""
        return self.out("aligned_locations.bed")

    @property
    def strand_neighbors_csv(self) -> str:
        """Per-region same/opposite x upstream/downstream gene records (4 slots)."""
        return self.out("strand_neighbors.csv")

    @property
    def region_neighbors_report(self) -> str:
        """Per-region MEME/TOMTOM report with the 4 strand-aware gene records."""
        return self.out("Region_Strand_Neighbors_Report.csv")

    @property
    def motif_instance_report(self) -> str:
        """One row per motif instance (MEME site / FIMO hit) with its own 4 gene slots."""
        return self.out("Motif_Instance_Neighbors_Report.csv")

    @property
    def meme_output_dir(self) -> str:
        return self.out("meme_output")

    @property
    def tomtom_output_dir(self) -> str:
        return self.out("tomtom_output")

    @property
    def meme_txt_path(self) -> str:
        return self.meme_txt or os.path.join(self.meme_output_dir, "meme.txt")

    @property
    def meme_xml_path(self) -> str:
        return os.path.join(self.meme_output_dir, "meme.xml")

    @property
    def tomtom_tsv_path(self) -> str:
        return self.tomtom_tsv or os.path.join(self.tomtom_output_dir, "tomtom.tsv")

    @property
    def fimo_output_dir(self) -> str:
        return self.out("fimo_output")

    @property
    def fimo_tsv_path(self) -> str:
        return os.path.join(self.fimo_output_dir, "fimo.tsv")

    @property
    def fimo_hits_bed_path(self) -> str:
        return self.out("fimo_hits.bed")

    @property
    def fimo_nearest_genes_bed_path(self) -> str:
        return self.out("fimo_nearest_genes.bed")

    @property
    def fimo_final_csv(self) -> str:
        return self.out("FIMO_Closest_Genes_Report.csv")

    @property
    def integrated_report(self) -> str:
        return self.out("integrated_report.txt")

    @property
    def tf_gene_mapping_report(self) -> str:
        return self.out("tf_gene_mapping.txt")

    @property
    def final_csv(self) -> str:
        return self.out("TF_Closest_Genes_Report.csv")
