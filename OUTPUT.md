# Motif2Gene Output Guide

This document explains what files are produced in each Motif2Gene run output folder.

## Where outputs are stored

Each run creates a folder under your output root. Example backup location:

- `C:\Users\sriha\Documents\Motif2Gene\dis_spring_pipeline-output-backup`

Example run folder:

- `YPETHANOL_top200_FR`

## Example folder layout (`YPETHANOL_top200_FR`)

```text
YPETHANOL_top200_FR/
├── run_summary.json
├── TF_Closest_Genes_Report.csv
├── integrated_report.txt
├── tf_gene_mapping.txt
├── _input_regions_count.txt
├── aligned.sam
├── aligned.bed
├── nearest_genes.bed
├── reference.bed
├── meme_output/
│   ├── meme.txt
│   ├── meme.xml
│   ├── meme.html
│   ├── logo*.eps
│   └── meme_stderr.log
└── tomtom_output/
    ├── tomtom.tsv
    ├── tomtom.xml
    ├── tomtom.html
    └── tomtom_stderr.log
```

## What each file means

- `run_summary.json`
  - Compact run-level metrics (counts + percentages).
  - For `YPETHANOL_top200_FR`: 200 input regions, 194 aligned, 15 motifs, 28 TF matches.

- `TF_Closest_Genes_Report.csv`
  - Final analysis-ready table.
  - Main columns: `TF_ID`, `TF_Name`, `Gene`, `Region_Count`.

- `integrated_report.txt`
  - Intermediate merged report linking motif hits, TF matches, and gene context.

- `tf_gene_mapping.txt`
  - Detailed text mapping from TFs to associated genes before final CSV formatting.

- `_input_regions_count.txt`
  - Number of input regions detected from the uploaded FASTA.

- `aligned.sam`
  - Raw Bowtie2 alignment output.

- `aligned.bed`
  - BED-converted aligned intervals derived from the SAM.

- `reference.bed`
  - Gene feature intervals extracted from reference GFF/GFF3.

- `nearest_genes.bed`
  - Aligned intervals annotated with nearest/overlapping gene information.

- `meme_output/`
  - Motif discovery outputs from MEME:
    - `meme.txt`, `meme.xml`, `meme.html`
    - `logo*.eps` motif logos
    - `meme_stderr.log` tool stderr log

- `tomtom_output/`
  - Motif-to-TF match outputs from TOMTOM:
    - `tomtom.tsv`, `tomtom.xml`, `tomtom.html`
    - `tomtom_stderr.log` tool stderr log

## Optional files

- `literature_report_curated.md` or `literature_report.md`
  - Appears only if optional literature/citation workflow is run.

## Recommended files to share internally

For quick scientific review, share these first:

1. `run_summary.json`
2. `TF_Closest_Genes_Report.csv`
3. `integrated_report.txt`
4. `meme_output/meme.html`
5. `tomtom_output/tomtom.tsv`

For full reproducibility/audit, share the complete run folder ZIP.
