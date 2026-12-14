# Prompt for Generating Motif2Gene Architecture Diagram

Use this prompt with any AI diagram/image generator (Napkin AI, Eraser.io, Mermaid, draw.io AI, etc.).

---

## Prompt (Copy-Paste Ready)

```
Create a professional software architecture diagram for "Motif2Gene", a containerized bioinformatics pipeline with a web UI. Use a clean, modern style with rounded rectangles, color-coded sections, and directional arrows showing data flow. Layout should flow top-to-bottom.

=== TOP LAYER: User Interface ===
- A "Browser" box on the far left connecting via "HTTP :8501" to the Docker container
- Inside the container, show "Streamlit Web UI (app.py)" as the top component
- The UI has 4 tabs: "Run Pipeline", "Results", "Explore", "Compare"
- A sidebar with: "Reference Manager", "JASPAR DB Manager", "Run History", "Settings"

=== MIDDLE LAYER: Pipeline Orchestrator ===
- "Pipeline Orchestrator (pipeline_core.py)" receives a "PipelineConfig" from the UI
- It supports 3 run modes shown as badges: "Full", "Skip Motifs", "Report Only"
- A "Summary Collector" sub-component outputs "run_summary.json"

=== CORE LAYER: Pipeline Steps (show as a numbered flow) ===
Show 9 steps as a connected pipeline with arrows between them. Group into 3 colored sections:

GREEN section — "Alignment & Gene Mapping" (Steps 1-4):
  1. GFF → BED (convert_gff2bed.py)
  2. Bowtie2 Align (bowtie2_runner.py) — mark with external tool icon "Bowtie2"
  3. SAM → BED (sam_to_bed.py)
  4. Nearest Genes (bedtools_closest.py) — note "Pure Python"

BLUE section — "Motif Discovery" (Steps 5-6):
  5. MEME Motifs (meme_runner.py) — mark with external tool icon "MEME Suite 5.5.5"
  6. TOMTOM TF Matching (meme_runner.py) — mark with external tool icon "TOMTOM"

PURPLE section — "Report Generation" (Steps 7-9):
  7. Integrate (interpret_meme_tomtom_genes.py)
  8. Map TFs → Genes (map_tomtom_tfs_to_genes.py)
  9. Final CSV (build_tf_closest_genes_report.py)

Show dotted lines from Steps 5-6 bypassing to Step 7 for "Skip Motifs" mode.
Show dotted lines from input directly to Step 7 for "Report Only" mode.

=== BOTTOM LAYER: Storage ===
Two Docker volume cylinders:
  1. "pipeline-output" → /app/output/ — contains per-run folders with all intermediate and final files
  2. "pipeline-data" → /app/data/ — contains stored references (FASTA, GFF, meta.json) and JASPAR databases

=== SIDE: File Format Flow ===
On the right side, show the data transformation chain:
  FASTA + GFF → BED → SAM → BED → nearest_genes.bed
  FASTA → meme.txt/xml → tomtom.tsv
  All merge → integrated_report.txt → tf_gene_mapping.txt → TF_Closest_Genes_Report.csv

=== INPUT ICONS (top-left) ===
Show 4 input file types with icons:
  - Reference Genome (FASTA) 🧬
  - Gene Annotations (GFF) 📋
  - Important Regions (FASTA) 🎯
  - JASPAR Database (MEME format) 📄

=== OUTPUT ICONS (bottom-right) ===
Show key outputs:
  - TF_Closest_Genes_Report.csv 📊
  - run_summary.json 📋
  - Motif Logos (PNG) 🖼️
  - Interactive Charts (Plotly) 📈
  - TF-Gene Network Graph 🕸️

=== STYLE ===
- Use a light background (#F8FAFC)
- Green (#38ef7d) for alignment steps
- Blue (#667eea) for motif discovery steps
- Purple (#764ba2) for report generation steps
- Orange (#f59e0b) for storage volumes
- Gray (#94a3b8) for external tools
- Container border in dark blue (#1e3a5f) with "Docker Container" label
- Font: clean sans-serif
- Title: "Motif2Gene — Architecture" at the top
- Subtitle: "From Motifs to Genes — Transcription Factor Analysis Pipeline"
```

---

## Mermaid.js Version (for GitHub / Markdown rendering)

```mermaid
graph TB
    subgraph Browser["🌐 Browser"]
        UI_ACCESS["http://localhost:8501"]
    end

    subgraph DOCKER["🐳 Docker Container — motif2gene"]
        subgraph STREAMLIT["Streamlit Web UI (app.py)"]
            TABS["Tabs: Run | Results | Explore | Compare"]
            SIDEBAR["Sidebar: References · JASPAR · History · Settings"]
        end

        CONFIG["PipelineConfig<br/>(pipeline_config.py)"]
        ORCH["Pipeline Orchestrator<br/>(pipeline_core.py)"]
        SUMMARY["Summary Collector<br/>→ run_summary.json"]

        subgraph ALIGN["🟢 Alignment & Gene Mapping"]
            S1["① GFF → BED<br/>convert_gff2bed.py"]
            S2["② Bowtie2 Align<br/>bowtie2_runner.py"]
            S3["③ SAM → BED<br/>sam_to_bed.py"]
            S4["④ Nearest Genes<br/>bedtools_closest.py"]
        end

        subgraph MOTIF["🔵 Motif Discovery"]
            S5["⑤ MEME Motifs<br/>meme_runner.py"]
            S6["⑥ TOMTOM TF Match<br/>meme_runner.py"]
        end

        subgraph REPORT["🟣 Report Generation"]
            S7["⑦ Integrate<br/>interpret_meme_tomtom_genes.py"]
            S8["⑧ Map TFs → Genes<br/>map_tomtom_tfs_to_genes.py"]
            S9["⑨ Final CSV<br/>build_tf_closest_genes_report.py"]
        end

        subgraph STORAGE["🗄️ Persistent Storage"]
            VOL_OUT[("pipeline-output<br/>/app/output/")]
            VOL_DATA[("pipeline-data<br/>/app/data/")]
        end
    end

    subgraph INPUTS["📥 Inputs"]
        REF_FASTA["Reference FASTA"]
        GFF["Gene Annotations GFF"]
        REGIONS["Regions FASTA"]
        JASPAR["JASPAR DB (.meme)"]
    end

    subgraph OUTPUTS["📤 Outputs"]
        CSV["TF_Closest_Genes_Report.csv"]
        JSON_SUM["run_summary.json"]
        LOGOS["Motif Logos (PNG)"]
        CHARTS["Interactive Charts"]
    end

    Browser -->|HTTP :8501| STREAMLIT
    STREAMLIT --> CONFIG
    CONFIG --> ORCH
    ORCH --> SUMMARY

    INPUTS --> ORCH

    ORCH --> S1 --> S2 --> S3 --> S4
    S4 --> S7
    ORCH --> S5 --> S6
    S6 --> S7
    S7 --> S8 --> S9

    S9 --> VOL_OUT
    SUMMARY --> VOL_OUT
    VOL_DATA --> STREAMLIT

    VOL_OUT --> OUTPUTS

    classDef green fill:#d1fae5,stroke:#38ef7d,stroke-width:2px
    classDef blue fill:#dbeafe,stroke:#667eea,stroke-width:2px
    classDef purple fill:#ede9fe,stroke:#764ba2,stroke-width:2px
    classDef orange fill:#fef3c7,stroke:#f59e0b,stroke-width:2px

    class S1,S2,S3,S4 green
    class S5,S6 blue
    class S7,S8,S9 purple
    class VOL_OUT,VOL_DATA orange
```

---

## Simplified Prompt (for quick generation)

```
Architecture diagram for "Motif2Gene" bioinformatics pipeline:

User → Browser → Streamlit UI (4 tabs) → Pipeline Orchestrator →
  Step 1: GFF→BED
  Step 2: Bowtie2 alignment
  Step 3: SAM→BED
  Step 4: Nearest gene finder
  Step 5: MEME motif discovery
  Step 6: TOMTOM TF matching
  Step 7: Integration
  Step 8: TF-gene mapping
  Step 9: Final CSV report

All inside Docker container with 2 persistent volumes (output + data).
3 run modes: Full (all steps), Skip Motifs (skip 5-6), Report Only (only 7-9).
Outputs: CSV report, summary JSON, motif logos, interactive Plotly charts.
Color-code: green for alignment, blue for motif discovery, purple for reports.
```
