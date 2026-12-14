# RE Traceability Framework × Motif2Gene (case study)

This folder holds **everything used to define, apply, and write up the Requirements Engineering traceability framework** on Motif2Gene as a case study.

It does **not** include Motif2Gene pipeline/source code (Bowtie2/MEME runners, Docker, Streamlit app). Those live in the main `DIS_SPRING` repo. What you need here is the **RE layer**: requirements, pilot instrumentation, case-study *outputs* used for the walkthrough, paper, and notes.

## Layout

```
RE_Traceability_Motif2Gene/
├── README.md
├── 01_paper/                          ← final IEEE paper + figure
│   ├── RE_paper_motif2gene_ieee.tex
│   └── figures/motif2gene_traceability_architecture.png
├── 02_framework_pilot/                ← RE framework application (the “source” for the pilot)
│   ├── build_pilot_artifacts.py       ← generates manifests / bundles / validation
│   ├── run_manifest.json
│   ├── evidence_bundles.json
│   ├── trace_validation_report.json
│   └── llm_trace_comparison.md
├── 03_case_study_inputs/              ← archived Motif2Gene *outputs* needed to regenerate the pilot
│   ├── TF_Closest_Genes_Report.csv
│   ├── run_summary.json
│   ├── aligned.bed, nearest_genes.bed
│   ├── meme_output/meme.txt
│   ├── tomtom_output/tomtom.tsv
│   └── literature_report*.md
├── 04_proposal_and_notes/             ← proposal + drafting notes
│   ├── requirements_traceability_motif2gene_proposal.tex
│   ├── RE_paper_motif2gene_CONTENT.md
│   └── RE_PAPER_BUILD.md
└── 05_supplement_zip/                 ← ready to zip for venue upload
    └── (same pilot artifacts + README_supplement.md)
```

## What belongs where

| Goal | Use |
|------|-----|
| Update / extend the **framework** | Edit `02_framework_pilot/build_pilot_artifacts.py` (schemas, metrics, enrichment) |
| Re-run pilot on the **same case study** | `python 02_framework_pilot/build_pilot_artifacts.py` (defaults to `03_case_study_inputs/`) |
| Edit / submit the **paper** | Work in `01_paper/` |
| Optional **supplementary ZIP** | Zip contents of `05_supplement_zip/` → e.g. `Vemuri_Motif2Gene_RE_Supplement.zip` |
| Recover **proposal / early drafts** | `04_proposal_and_notes/` |

## Compile paper

From `01_paper/`:

```bash
pdflatex RE_paper_motif2gene_ieee.tex
pdflatex RE_paper_motif2gene_ieee.tex
```

Requires `IEEEtran.cls` (TeX Live / MiKTeX).

## Regenerate framework pilot

From this package root (or from `02_framework_pilot/`):

```bash
python 02_framework_pilot/build_pilot_artifacts.py
```

Then copy updated JSON into `05_supplement_zip/` if you are refreshing the venue ZIP.

## Not included (by design)

- Motif2Gene Python package / Docker / Streamlit UI  
- Full phenotype batch outputs beyond the YPETHANOL case-study slice  
- MEME logo EPS / HTML dumps (not needed for RE pilot regeneration)

If you later **embed** emitters into Motif2Gene itself, keep those changes in the main repo and document the interface here under `02_framework_pilot/`.
