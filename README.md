# Motif2Gene

A fully self-contained, Dockerized pipeline with an interactive **Streamlit web UI** for mapping transcription factors (TFs) to their closest genes using MEME Suite motif analysis and Bowtie2 alignment.

## Prerequisites

- **Docker** (with Docker Compose) — that's it, nothing else needed.
  - [Install Docker Desktop](https://docs.docker.com/get-docker/) (Windows / Mac / Linux)

## Quick Start

```bash
git clone <your-repo-url>
cd <repo-location>
docker compose up --build
```

Open **http://localhost:8501** in your browser.

> First build takes ~10–15 minutes (compiles MEME Suite from source). Subsequent starts are instant.

## How to Use

### 1. Add a Reference Genome (one-time)

In the **sidebar → Resources → Reference Genomes**:

1. Enter a short name (e.g. `yeast`, `ecoli`)
2. Upload your reference **FASTA** and gene annotation **GFF** file
3. If using yeast with NCBI FASTA, check "Yeast chrom mapping"
4. Click **Save**

The reference is stored persistently — you never need to re-upload it.

### 2. Run the Pipeline

1. Go to **▶️ Run Pipeline** tab
2. Select your stored reference (or upload one-time files)
3. Upload your **Important Regions FASTA**
4. Pick a JASPAR database (JASPAR 2024 CORE Fungi is bundled by default)
5. Name your output folder
6. Click **Run Pipeline**

### 3. Explore Results

- **📊 Results** — metric cards, interactive Plotly charts, TF-Gene network graph, motif logos, filterable data table
- **🔬 Explore** — drill into individual TFs or genes with per-entity charts
- **🔄 Compare** — side-by-side comparison of two runs (TF/gene overlap, grouped bar charts)

## What the Pipeline Does

1. **Aligns** important genomic regions to a reference genome (Bowtie2)
2. **Discovers motifs** in the regions (MEME)
3. **Matches motifs to known TFs** (TOMTOM vs JASPAR database)
4. **Finds the nearest gene** for each region
5. **Maps TFs to genes** and produces a final CSV report

## Run Modes

| Mode | You Provide | Pipeline Runs |
|------|------------|---------------|
| **Full Pipeline** | Regions FASTA + Reference FASTA + GFF | Bowtie2 → MEME → TOMTOM → Reports |
| **Skip Motif Discovery** | Above + `meme.txt` + `tomtom.tsv` | Bowtie2 → Reports (skips MEME/TOMTOM) |
| **Report Only** | `meme.txt` + `tomtom.tsv` + `nearest_genes.bed` | Report generation only |

## Organism Support

Works with **any organism**. The pipeline:

- Automatically extracts gene features from your GFF file (by feature type: gene, ncRNA_gene, pseudogene, etc.)
- No organism-specific configuration required — just upload FASTA + GFF
- For yeast specifically: a chromosome mapping option handles NCBI accession → chrI/chrII naming differences
- JASPAR 2024 CORE Fungi is bundled; upload any other JASPAR `.meme` database for other organisms

## Output

Final CSV: `TF_Closest_Genes_Report.csv`

| TF_ID | TF_Name | Gene | Region_Count |
|-------|---------|------|-------------|
| MA0287.1 | TF_MA0287.1 | YGL210W | 42 |

All outputs (SAM, BED, MEME, TOMTOM, reports) are downloadable as individual files or as a ZIP.

## Data Persistence

All data is stored in Docker volumes and survives container restarts:

- **Reference genomes** — stored once, reused across runs
- **JASPAR databases** — bundled default + your uploads
- **Pipeline outputs** — all runs preserved with download/delete management

To start completely fresh:

```bash
docker compose down -v
docker compose up --build
```

## CLI Usage (Alternative)

```bash
# Inside the container
docker exec -it dis_spring-motif2gene-1 python run_pipeline.py \
    --regions-fasta regions.fa \
    --reference-fasta genome.fsa \
    --gff annotations.gff \
    --output-dir ./results \
    --name my_analysis
```

## Architecture

```
Browser → Streamlit UI (app.py, port 8501)
              │
              ▼
        PipelineConfig → pipeline_core.py (orchestrator)
              │
    ┌────┬────┼────┬────┬────┐
    ▼    ▼    ▼    ▼    ▼    ▼
  GFF→  BT2  SAM→ Near  MEME TOMTOM
  BED       BED  Genes    │
                     ┌────┼────┐
                     ▼    ▼    ▼
                  Integrate Map  CSV
```

## Project Structure

```
├── app.py                             # Streamlit web UI
├── pipeline_core.py                   # Pipeline orchestrator
├── pipeline_config.py                 # Config dataclass
├── reference_store.py                 # Reference/JASPAR persistence
├── run_pipeline.py                    # CLI entry point
├── bowtie2_runner.py                  # Bowtie2 wrapper
├── meme_runner.py                     # MEME/TOMTOM wrapper
├── convert_gff2bed.py                 # GFF → BED (smart gene extraction)
├── sam_to_bed.py                      # SAM → BED
├── extract_coordinates.py             # Coordinate extraction
├── bedtools_closest.py                # Nearest gene finder
├── interpret_meme_tomtom_genes.py     # MEME+TOMTOM+genes integration
├── map_tomtom_tfs_to_genes.py         # TF→gene mapping
├── build_tf_closest_genes_report.py   # Final CSV builder
├── Dockerfile                         # Docker image (Ubuntu + Python + Bowtie2 + MEME)
├── docker-compose.yml                 # Docker Compose with persistent volumes
└── requirements.txt                   # Python deps (streamlit, pandas, plotly, networkx)
```

## Stopping / Restarting

```bash
# Stop
docker compose down

# Restart (keeps all data)
docker compose up

# Full rebuild (if code changed)
docker compose up --build

# Reset everything (delete all data)
docker compose down -v
```
