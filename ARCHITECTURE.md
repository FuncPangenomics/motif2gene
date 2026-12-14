# Motif2Gene — Architecture Document

## 1. Overview

**Motif2Gene** is a containerized bioinformatics pipeline that discovers transcription factor (TF) binding motifs in genomic regions of interest and maps them to the nearest genes. It ships as a single Docker image with a Streamlit web UI, making it fully self-contained and organism-agnostic.

**Key capabilities:**
- Align important genomic regions to a reference genome (Bowtie2)
- Discover motifs in those regions (MEME Suite)
- Match motifs to known TFs (TOMTOM / JASPAR)
- Map TFs to their nearest genes
- Interactive visualization: charts, network graphs, filterable tables
- Side-by-side run comparison
- Persistent storage for references, JASPAR databases, and run outputs

---

## 2. System Context

```
┌──────────────┐       HTTP :8501        ┌─────────────────────────────────────┐
│   Browser    │ ◄────────────────────► │     Docker Container (motif2gene)  │
│  (any OS)    │                         │                                     │
└──────────────┘                         │  ┌─────────────────────────────┐   │
                                         │  │  Streamlit Web UI (app.py)  │   │
                                         │  └──────────┬──────────────────┘   │
                                         │             │                       │
                                         │  ┌──────────▼──────────────────┐   │
                                         │  │  Pipeline Orchestrator      │   │
                                         │  │  (motif2gene/pipeline_core) │   │
                                         │  └──────────┬──────────────────┘   │
                                         │             │                       │
                                         │  ┌──────────▼──────────────────┐   │
                                         │  │  Pipeline Step Modules      │   │
                                         │  │  (9 Python modules)         │   │
                                         │  └──────────┬──────────────────┘   │
                                         │             │                       │
                                         │  ┌──────────▼──────────────────┐   │
                                         │  │  External Tools             │   │
                                         │  │  Bowtie2 · MEME · TOMTOM   │   │
                                         │  └─────────────────────────────┘   │
                                         │                                     │
                                         │  ┌─────────┐  ┌──────────────┐    │
                                         │  │ Vol:     │  │ Vol:          │    │
                                         │  │ /output  │  │ /data         │    │
                                         │  └─────────┘  └──────────────┘    │
                                         └─────────────────────────────────────┘
```

---

## 3. Technology Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| **OS** | Ubuntu | 22.04 (Docker base) |
| **Language** | Python | 3.11 |
| **Web UI** | Streamlit | >= 1.30.0 |
| **Visualization** | Plotly, NetworkX | >= 5.18.0, >= 3.2 |
| **Data** | pandas | >= 2.0.0 |
| **Alignment** | Bowtie2 | system package |
| **Motif Discovery** | MEME Suite | 5.5.5 (built from source) |
| **TF Matching** | TOMTOM (MEME Suite) | 5.5.5 |
| **Motif Database** | JASPAR 2024 | Fungi core (bundled) |
| **Containerization** | Docker, Docker Compose | latest |
| **Gene Proximity** | Custom Python (pure) | `motif2gene/bedtools_closest.py` |

---

## 4. Module Architecture

### 4.1 Module Dependency Graph

```
app.py (Streamlit UI) — imports motif2gene.*
run_pipeline.py (CLI) — imports motif2gene.*

motif2gene/  (Python package)
  ├── pipeline_config.py        ← PipelineConfig dataclass
  ├── pipeline_core.py            ← Orchestrator
  │     ├── convert_gff2bed.py         Step 1: GFF → BED
  │     ├── bowtie2_runner.py          Step 2: Index + Align
  │     ├── sam_to_bed.py              Step 3: SAM → BED
  │     ├── bedtools_closest.py        Step 4: Nearest genes
  │     ├── meme_runner.py             Step 5-6: MEME + TOMTOM
  │     ├── interpret_meme_tomtom_genes.py   Step 7: Integrate
  │     ├── map_tomtom_tfs_to_genes.py       Step 8: Map TFs → genes
  │     └── build_tf_closest_genes_report.py Step 9: Final CSV
  ├── reference_store.py        ← Persistent reference/JASPAR CRUD
  └── llm_literature.py         ← Optional literature reports (UI-invoked)
```

### 4.2 Module Details

| # | Module | Lines | Responsibility | External Deps |
|---|--------|-------|----------------|---------------|
| 1 | `app.py` | ~920 | Web UI: sidebar, 4 tabs, charts, file management | streamlit, plotly, networkx, pandas |
| 2 | `pipeline_core.py` | ~280 | Orchestrate steps, progress callbacks, summary collection | — |
| 3 | `pipeline_config.py` | ~140 | Dataclass with validation and derived paths | — |
| 4 | `reference_store.py` | ~165 | CRUD for stored reference genomes and JASPAR DBs | — |
| 5 | `convert_gff2bed.py` | ~125 | Parse GFF3, extract gene features, write BED | — |
| 6 | `bowtie2_runner.py` | ~105 | Subprocess wrapper for `bowtie2-build` and `bowtie2` | bowtie2 (CLI) |
| 7 | `sam_to_bed.py` | ~100 | Parse SAM, decode CIGAR, write BED | — |
| 8 | `bedtools_closest.py` | ~190 | Pure-Python nearest-gene finder with chrom mapping | — |
| 9 | `meme_runner.py` | ~190 | Subprocess wrapper for `meme` and `tomtom` | meme, tomtom (CLI) |
| 10 | `interpret_meme_tomtom_genes.py` | ~205 | Merge motifs + TFs + gene annotations | — |
| 11 | `map_tomtom_tfs_to_genes.py` | ~205 | Build TF → gene mapping report | — |
| 12 | `build_tf_closest_genes_report.py` | ~80 | Parse mapping report, emit final CSV | — |
| 13 | `run_pipeline.py` | ~120 | CLI entry point (alternative to Streamlit) | argparse |

---

## 5. Pipeline Data Flow

### 5.1 Full Pipeline (9 steps)

```
                    ┌──────────────┐
                    │ User Inputs  │
                    └──────┬───────┘
                           │
          ┌────────────────┼────────────────┐
          │                │                │
    Reference GFF    Reference FASTA   Regions FASTA
          │                │                │
          ▼                │                │
  ┌───────────────┐        │                │
  │ 1. GFF → BED  │        │                │
  │ convert_gff2bed│        │                │
  └───────┬───────┘        │                │
          │                │                │
   reference.bed           │                │
          │                ▼                ▼
          │        ┌───────────────────────────┐
          │        │ 2. Bowtie2 Align           │
          │        │ bowtie2_runner              │
          │        └───────────┬───────────────┘
          │                    │
          │              aligned.sam
          │                    │
          │                    ▼
          │        ┌───────────────────────────┐
          │        │ 3. SAM → BED               │
          │        │ sam_to_bed                  │
          │        └───────────┬───────────────┘
          │                    │
          │              aligned.bed
          │                    │
          ▼                    ▼
  ┌────────────────────────────────────┐
  │ 4. Nearest Genes                    │
  │ bedtools_closest (+ chrom_mapping)  │
  └────────────────┬───────────────────┘
                   │
            nearest_genes.bed
                   │
                   │          Regions FASTA     JASPAR DB
                   │               │                │
                   │               ▼                │
                   │     ┌─────────────────┐        │
                   │     │ 5. MEME Motifs   │        │
                   │     │ meme_runner      │        │
                   │     └────────┬────────┘        │
                   │              │                  │
                   │        meme.txt / meme.xml      │
                   │              │                  │
                   │              ▼                  ▼
                   │     ┌──────────────────────────────┐
                   │     │ 6. TOMTOM TF Matching         │
                   │     │ meme_runner                    │
                   │     └────────────┬─────────────────┘
                   │                  │
                   │            tomtom.tsv
                   │                  │
                   ▼                  ▼
          ┌────────────────────────────────────┐
          │ 7. Integrate                        │
          │ interpret_meme_tomtom_genes          │
          │ (meme.txt + tomtom.tsv + genes.bed) │
          └────────────────┬───────────────────┘
                           │
                  integrated_report.txt
                           │
                           ▼
          ┌────────────────────────────────────┐
          │ 8. Map TFs → Genes                  │
          │ map_tomtom_tfs_to_genes              │
          └────────────────┬───────────────────┘
                           │
                  tf_gene_mapping.txt
                           │
                           ▼
          ┌────────────────────────────────────┐
          │ 9. Final CSV Report                 │
          │ build_tf_closest_genes_report        │
          └────────────────┬───────────────────┘
                           │
                           ▼
              TF_Closest_Genes_Report.csv
                    +
              run_summary.json
```

### 5.2 Run Modes

| Mode | Steps Executed | Required Inputs |
|------|---------------|-----------------|
| **full** | 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 | Reference FASTA, GFF, Regions FASTA, JASPAR DB |
| **skip_motifs** | 1 → 2 → 3 → 4 → 7 → 8 → 9 | Reference FASTA, GFF, Regions FASTA, pre-computed meme.txt + tomtom.tsv |
| **report_only** | 7 → 8 → 9 | Pre-computed meme.txt, tomtom.tsv, nearest_genes.bed |

---

## 6. File Format Reference

### 6.1 Input Formats

| Format | Extension | Description |
|--------|-----------|-------------|
| **FASTA** | .fa, .fasta, .fsa, .fna | Nucleotide sequences (reference genome or regions) |
| **GFF3** | .gff, .gff3 | Gene feature annotations (chromosome, start, end, type, name) |
| **MEME** | .meme, .txt | JASPAR position frequency matrices in MEME format |

### 6.2 Intermediate Formats

| File | Format | Producer | Consumer | Key Columns |
|------|--------|----------|----------|-------------|
| `reference.bed` | BED6 | convert_gff2bed | bedtools_closest | chrom, start, end, gene_name, score, strand |
| `aligned.sam` | SAM | bowtie2_runner | sam_to_bed | QNAME, FLAG, RNAME, POS, MAPQ, CIGAR |
| `aligned.bed` | BED12 | sam_to_bed | bedtools_closest | chrom, start, end, region_id, mapq, strand, metadata |
| `nearest_genes.bed` | BED14 | bedtools_closest | interpret, map_tfs | query coords + gene coords + distance + overlap |
| `meme.txt` | MEME text | meme_runner | interpret, map_tfs | MOTIF blocks with consensus, width, sites, E-value |
| `meme.xml` | MEME XML | meme_runner | tomtom | Full MEME output for TOMTOM input |
| `tomtom.tsv` | TSV | meme_runner | interpret, map_tfs | Query_ID, Target_ID, p-value, E-value, q-value |
| `integrated_report.txt` | Text | interpret | map_tfs | Summary stats, motif-by-motif analysis, region-by-region |
| `tf_gene_mapping.txt` | Text | map_tfs | build_report | TF ID (Name), gene list with region counts |

### 6.3 Output Formats

| File | Format | Description |
|------|--------|-------------|
| `TF_Closest_Genes_Report.csv` | CSV | Final report: TF_ID, TF_Name, Gene, Region_Count |
| `run_summary.json` | JSON | Pipeline statistics (aligned regions, overlaps, motifs, TFs, top genes) |
| `logo*.png` | PNG | Visual motif logos from MEME |

---

## 7. Storage Architecture

### 7.1 Docker Volumes

```
Docker Host
  │
  ├── Volume: pipeline-output  ──►  /app/output/
  │     └── <analysis_name>/
  │           ├── reference.bed
  │           ├── bt2_index.*
  │           ├── aligned.sam
  │           ├── aligned.bed
  │           ├── nearest_genes.bed
  │           ├── meme_output/
  │           │     ├── meme.txt, meme.xml
  │           │     └── logo*.png, logo*.eps
  │           ├── tomtom_output/
  │           │     └── tomtom.tsv
  │           ├── integrated_report.txt
  │           ├── tf_gene_mapping.txt
  │           ├── TF_Closest_Genes_Report.csv
  │           ├── run_summary.json
  │           └── _input_regions_count.txt
  │
  └── Volume: pipeline-data  ──►  /app/data/
        ├── references/
        │     └── <name>/
        │           ├── meta.json
        │           ├── reference.fasta
        │           └── annotations.gff
        └── jaspar/
              └── <filename>.meme
```

### 7.2 Reference Metadata (meta.json)

```json
{
  "display_name": "S. cerevisiae S288C",
  "fasta_filename": "GCF_000146045.2_genomic.fna",
  "gff_filename": "GCF_000146045.2_genomic.gff",
  "chrom_mapping": {
    "ref|NC_001133|": "chrI",
    "ref|NC_001134|": "chrII"
  }
}
```

### 7.3 Run Summary (run_summary.json)

```json
{
  "analysis_name": "YPETHANOL",
  "run_mode": "full",
  "total_input_regions": 200,
  "aligned_regions": 194,
  "alignment_pct": 97.0,
  "nearest_gene_regions": 194,
  "regions_with_gene": 194,
  "regions_with_overlap": 165,
  "gene_overlap_pct": 85.1,
  "motifs_discovered": 15,
  "tf_matches": 28,
  "top_genes": ["YGR094W", "YNL270C", "YHR115C", "YGL150C", "YBR239C"]
}
```

---

## 8. UI Architecture

### 8.1 Page Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  SIDEBAR                          │  MAIN CONTENT                       │
│                                   │                                     │
│  🧬 Motif2Gene                    │  ┌───────────────────────────────┐  │
│                                   │  │  Header Banner (gradient)     │  │
│  📌 Resources                     │  └───────────────────────────────┘  │
│  ├─ 🧬 Reference Genomes          │                                     │
│  │    [List / Add / Delete]       │  ┌────┬────────┬─────────┬───────┐ │
│  └─ 📄 Motif DB (JASPAR)          │  │ ▶️  │ 📊     │ 🔬      │ 🔄    │ │
│       [List / Upload / Delete]    │  │ Run │Results │Explore  │Compare│ │
│                                   │  └────┴────────┴─────────┴───────┘ │
│  🧪 History                       │                                     │
│  └─ 📁 Previous Runs              │  ┌───────────────────────────────┐  │
│       [ZIP / Delete / Files]      │  │  Tab Content Area              │  │
│                                   │  │                                 │  │
│  ⚙ Settings                       │  │  (varies by active tab)        │  │
│  └─ Pipeline mode & output        │  │                                 │  │
│       [Mode / Folder name]        │  └───────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### 8.2 Tab Details

**Tab 1 — Run Pipeline:**
- Reference source (stored / upload)
- Regions FASTA upload
- JASPAR DB selector (full mode)
- Pre-computed file upload (skip_motifs / report_only)
- Pipeline step visualization (animated icons)
- Run button with real-time progress

**Tab 2 — Results:**
- Run selector with status badge
- Summary card (alignment, overlap, motifs, TFs, top genes)
- Metric cards (TFs, Genes, Pairs, Regions)
- Charts: Top TFs, Top Genes, Region Count Distribution
- TF–Gene Network graph (top 15 TFs)
- Motif logos gallery
- Filterable data table with CSV export

**Tab 3 — Explore:**
- Drill-down by TF or Gene
- Per-entity metrics and bar charts
- TOMTOM details for selected TF

**Tab 4 — Compare:**
- Two-run side-by-side
- Summary metrics with deltas
- TF and Gene overlap (Venn-style)
- Grouped bar chart comparison

---

## 9. Deployment Architecture

### 9.1 Docker Build

```dockerfile
FROM ubuntu:22.04

# System: bowtie2, build tools, Perl XML
# MEME Suite 5.5.5: built from source → /opt/meme/
# JASPAR 2024 Fungi: downloaded → /opt/jaspar/
# Python packages: streamlit, pandas, plotly, networkx
# App code: /app/*.py

EXPOSE 8501
HEALTHCHECK: curl http://localhost:8501/_stcore/health
CMD: streamlit run app.py
```

### 9.2 Docker Compose

```yaml
services:
  motif2gene:
    build: .
    ports: ["8501:8501"]
    volumes:
      - pipeline-output:/app/output    # Run results persist
      - pipeline-data:/app/data        # References & JASPAR persist
    restart: unless-stopped
```

### 9.3 Deployment Options

| Scenario | How |
|----------|-----|
| **Local (Windows/Mac)** | Docker Desktop → `docker compose up --build -d` → `http://localhost:8501` |
| **Remote Linux** | `docker compose up --build -d` → `http://<server-ip>:8501` |
| **SSH Tunnel** | `ssh -L 8501:localhost:8501 user@server` → `http://localhost:8501` |

---

## 10. Configuration Dataclass

```python
@dataclass
class PipelineConfig:
    name: str                          # Analysis name (output folder)
    regions_fasta: Optional[str]       # Important regions FASTA path
    reference_fasta: Optional[str]     # Reference genome FASTA path
    gff_file: Optional[str]            # Gene annotations GFF path
    output_dir: str                    # Output directory path
    run_mode: str                      # "full" | "skip_motifs" | "report_only"
    meme_txt: Optional[str]            # Pre-computed MEME output
    tomtom_tsv: Optional[str]          # Pre-computed TOMTOM output
    aligned_sam: Optional[str]         # Pre-computed SAM alignment
    nearest_genes_bed: Optional[str]   # Pre-computed nearest genes
    jaspar_db: Optional[str]           # JASPAR database path
    chrom_mapping: dict                # NCBI accession → chr name map

    # Derived properties (auto-computed from output_dir):
    # reference_bed, aligned_sam_path, aligned_bed_path,
    # nearest_genes_bed_path, meme_output_dir, tomtom_output_dir,
    # meme_txt_path, meme_xml_path, tomtom_tsv_path,
    # integrated_report, tf_gene_mapping_report, final_csv
```

---

## 11. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Pure-Python bedtools_closest** | Avoids bedtools binary dependency; simpler Docker image |
| **Subprocess for Bowtie2/MEME** | These are complex C tools; wrapping is cleaner than re-implementing |
| **Docker volumes for persistence** | Container rebuilds don't lose data |
| **Organism-agnostic design** | Chrom mapping + generic gene regex support any genome |
| **Summary JSON auto-generation** | Can regenerate stats for runs that predate the feature |
| **Three run modes** | Allows re-running expensive steps (MEME takes minutes) without full re-run |
| **Streamlit single-page app** | Simple deployment, no frontend build step, Python-only |

---

## 12. Summary Statistics Pipeline

After each run, `pipeline_core.collect_summary()` parses output files:

| Statistic | Source File | Method |
|-----------|------------|--------|
| Total input regions | regions.fasta | Count `>` headers |
| Aligned regions | aligned.bed | Count non-header lines |
| Regions with nearest gene | nearest_genes.bed | Count rows where gene_name ≠ "." |
| Regions overlapping genes | nearest_genes.bed | Count rows where Overlap = "Yes" |
| Motifs discovered | meme.txt | Count `MOTIF` lines |
| Unique TF matches | tomtom.tsv | Count unique Target_ID values |
| Top genes | TF_Closest_Genes_Report.csv | Sum Region_Count per gene, take top 5 |
| Alignment rate | computed | aligned / total × 100 |
| Gene overlap rate | computed | overlapping / aligned × 100 |

---

## 13. Error Handling

| Layer | Strategy |
|-------|----------|
| **PipelineConfig.validate()** | Pre-flight checks for all required files before running |
| **pipeline_core step loop** | Catches exceptions per step, wraps with step context, re-raises |
| **meme_runner** | Tolerates exit code 1 if output files exist (Perl XML warnings) |
| **bedtools_closest** | Lenient gene filter when no organism-specific config provided |
| **app.py** | Shows error + log expander on failure; balloons + toast on success |
| **Summary collection** | Wrapped in try/except; failure doesn't block pipeline completion |

---

## 14. Future Enhancements

### 14.1 LLM-assisted Literature Analysis (optional post-run stage)

**Idea:** Add an optional step after report generation that uses an LLM + retrieval to produce an evidence-backed literature narrative for the run’s TFs, motifs, and genes.

- **Inputs**
  - `TF_Closest_Genes_Report.csv`
  - `integrated_report.txt`
  - `run_summary.json`
  - optional: motif logos (`logo*.png`) and `tomtom.tsv`
- **Outputs**
  - `literature_report.md` (and/or `literature_report.pdf`)
  - `citations.json` (structured citations + snippets + source URLs/DOIs)
  - `prompts_and_provenance.json` (queries, timestamps, model/tool versions)
- **What it would generate**
  - Short biological interpretation of the **top TFs and genes**
  - Known pathways / processes associated with the gene set
  - Conflicting findings and limitations (e.g., motif ambiguity, annotation gaps)
  - Suggested follow-up experiments (e.g., ChIP-qPCR targets)
- **Design notes**
  - Must be **optional** and run only when enabled (cost/time control)
  - Prefer **RAG** over “free-form” generation; every claim must cite sources
  - Cache results per run folder; deterministic re-runs via saved provenance

### 14.2 Other roadmap items

- **Enrichment analysis**: GO/KEGG/Reactome enrichment on top genes; export plots/tables.
- **Parameter sensitivity**: sweep TOMTOM q-value thresholds / motif count; compare stability.
- **Batch + queueing**: support multiple runs in a job queue; non-blocking UI execution.
- **Run manifest**: emit `run_manifest.json` with tool versions, parameters, input checksums.
- **Cloud storage support**: optional S3/GCS backends for references and run outputs.
