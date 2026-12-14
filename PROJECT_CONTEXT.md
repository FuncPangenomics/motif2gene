# Motif2Gene: project context (for new machines / new Cursor sessions)

Last updated: 2026-12-13. Read this first in any new chat.

## What this is
Motif2Gene is a post-hoc interpretation pipeline: model-important genomic regions (Enformer
input x gradient, top-200 x 101 bp per phenotype) -> Bowtie2 alignment -> nearest/overlapping
genes -> two motif branches: MEME -> TOMTOM (de novo) and FIMO vs JASPAR 2024 CORE fungi (known).
Paper: "Motif2Gene: A Post-Hoc Interpretation Pipeline Linking Machine Learning-Identified
Genomic Regions to Genes, Motifs, and Transcription Factors" (BIBM 2026).
Repo: https://github.com/FuncPangenomics/motif2gene (branch `main`).

The pipeline is CPU-only (Bowtie2, MEME, TOMTOM, FIMO). A GPU only matters for the Enformer
modeling work, not for this repo.

## Where things run
- **Local (dev):** Streamlit app (`app.py`, port 8501), CLI (`run_pipeline.py`), Docker
  (`Dockerfile`, `docker-compose.yml`).
- **NCGR (heavy runs):** `ssh -p 42935 tvemuri@skylight.ncgr.org`, project at
  `/home/tvemuri/Motif2Gene`. No Docker there; use the native scripts in `deploy/ncgr/`
  (see `deploy/ncgr/NCGR_DEPLOY.md`, `NCGR_RUN.md`). MEME Suite python:
  `/home/jm/sw/miniconda3/envs/memesuite/bin/python3`.
- **Auth:** set `NCGR_SSH_PASSWORD` in the shell or `.env` (gitignored), or use an SSH key.
  Never commit credentials. `.env` also holds `GROQ_API_KEY`, `M2G_GROQ_MODEL`,
  `M2G_CITATION_HARD_FAIL`.

## Key runs on NCGR (`data/output/`)
- `YPETHANOL_meme_n1000_evt005`, `YPACETATE_meme_n1000_evt005`: case-study runs
  (MEME `-nmotifs 1000 -evt 0.05`, ZOOPS, widths 6-20; TOMTOM defaults; FIMO q<=0.01 and p<=1e-4).
- 35-phenotype batch with the same settings (`run_batch_35_n1000_evt005_native.sh`).
- Shared random null (CSV + GC +/-2 points + unique in S288C): n=500 sets of 200 x 101 bp windows.
  Batch scripts: `deploy/ncgr/_start_batch_matched_null_csv_gc_n200.py`, `..._n300_add.py`;
  download/summary: `_download_matched_null_csv_gc_n500.py`, `_summarize_matched_null_csv_gc_n200.py`.
  Local stats: `matched_null_csv_gc_n500_paper_stats/`.
- Strand layer: `scripts/strand_nearest_Da.py`, launched by `deploy/ncgr/_put_strand_nearest_Da.py`.
  Output file name `closest_same_and_opposite_Da.csv` per phenotype under
  `data/output/strand_nearest_Da/` (reports call this layer `strand_nearest_ventana`; verify the
  remote folder with `ls`).
- Literature reports (strand-aware, curated): `data/output/literature_reports_strand_nearest_ventana/`
  (4 md files: YPETHANOL/YPACETATE x FIMO / TF_MEME_TOMTOM). Local copy:
  `Downloads/Motif2Gene_literature_reports_strand_nearest_ventana/`.

## Post-publication expansion: read `CHANGELOG.md` first
The BIBM paper is published; new work (4-way strand neighbors, alternative genome locations, count fixes)
is documented in `CHANGELOG.md`. Paper numbers stay reproducible: tag `bibm26-paper`, pipeline flag
`--paper-mode` / env `M2G_LEGACY_PAPER_MODE=1`, and `python scripts/verify_paper_mode.py --with-fimo-fixture`.
Summary reports (TF_Closest_Genes, FIMO closest-genes, integrated report) now count all genome locations
and use fixed region counting, so their numbers differ from the paper in default mode.

## 4-way strand-aware gene neighbors (built into the pipeline, Dec 2026)
- `motif2gene/strand_neighbors.py` gives, per region, the closest gene in 4 slots: Same_Up, Same_Down,
  Opp_Up, Opp_Down (strand relative to the region, direction by `bedtools -D a` sign). Each slot has
  Gene, Start, End, Strand, Distance_bp (signed), Overlap, Rank (1-4 by abs distance; ties: same strand
  first, then midpoint gap). `Rank1_Slot` / `Rank1_Gene` name the nearest of the four.
- Overlapping genes (distance 0) are placed Up/Down by gene midpoint vs region midpoint in the
  region's orientation and flagged Overlap = Yes.
- New pipeline step "Finding strand-aware gene neighbors" writes `strand_neighbors.csv`.
  `Region_Strand_Neighbors_Report.csv` (MEME/TOMTOM, per region) and the FIMO `*_Hit_Level_Report.csv`
  carry the slot columns. Aggregated reports (`TF_Closest_Genes_Report.csv`, FIMO closest-genes) are unchanged.
- Streamlit Results tab: "Strand-aware gene neighbors" section (compact/full view, filters).
- Multiple genome locations: Bowtie2's default run keeps ONE alignment per region (low MAPQ does NOT imply multi-copy:
  YPETHANOL's low-MAPQ regions are gapped single-locus alignments). A second pass `bowtie2 -k 10`
  (`bowtie2_runner.align_multi`, pipeline step "Finding alternative genome locations") finds other
  near-identical copies (alignment score within 12 of the best = about 2 mismatches; overlapping
  placements count as the same site). `aligned_locations.bed` lists primary (Location_Index 1) +
  alternatives. The primary alignment is unchanged. `strand_neighbors.csv`, the region report and the FIMO
  hit-level report get one row per location (FIMO hits are projected onto each location, each with its own
  nearest gene). Summary reports also count all locations (paper mode = primary only).
  Tested with real Bowtie2 2.4.4 -k 10 in Docker on all 45 local runs (docs/alt_location_survey_local_runs.tsv):
  YPETHANOL/YPACETATE have no alternatives; YPDKCL2M has 80/174 multi-location regions. Not tested on real
  FIMO hits in multi-location regions (only synthetic). See CHANGELOG.md.
- Existing runs: `python scripts/add_strand_neighbors_to_run.py RUN_DIR [RUN_DIR ...]
  --regions-fasta FA` (needs bowtie2 on PATH and RUN_DIR/bt2_index; or pass `--multi-sam`).
- Verified: rank-1 gene equals the old strand_nearest_Da priority-1 gene for 194/194 (YPETHANOL) and
  196/196 (YPACETATE) regions.

## Paper numbers (BIBM version; no strand-level content in it)
- YPETHANOL: 194/200 aligned, 165 overlap, 42 MEME motifs, 60 TOMTOM Target_IDs, FIMO q<=0.01
  = RLM1 (30 hits).
- YPACETATE: 196/200 aligned, 154 overlap, 38 motifs, 30 Target_IDs, FIMO = ROX1 (2 hits, one
  physical site).
- Null (n=500): mean 0.94 TF matches; empirical p=(r+1)/(n+1).
  35 phenotypes: all significant after BH (FDR 0.05), q 0.0023-0.0240; 30 at the 1/501 floor.
- Strand layer (post-paper, for rebuttal/future): EtOH RLM1 -> YNL270C same-strand overlap +
  YNL269W opposite upstream (~1.1-1.2 kb); Acetate ROX1 -> YHR122W opposite-strand overlap +
  YHR126C same-strand upstream (~5.5 kb). TFs unchanged; only neighbors/strand class are new.

## Decisions to keep
- No strand-aware content in the BIBM paper or the 20-min talk deck.
- Wording: "JASPAR 2024 CORE fungi".
- Literature reports: Crossref-verified titles and full `https://doi.org/...` URLs
  (fixed: Watanabe 1997 title, Aref S not Kao S, Gasmi title).
- Nearest gene != regulation; PWM match != in-vivo binding. Keep this wording.

## Files that live outside git (copy them manually)
- Paper: `Downloads/conference_101719_updated (2).tex`, `Downloads/Vemuri_Motif2Gene_BIBM26 (10).pdf`.
- Talk deck: `Desktop/Motif2Gene.pptx` (18 slides, matches the paper; speaker notes on Results and
  Random-region slides) and `Motif2Gene_backup_before_paper_sync.pptx`.
- Large data (large, gitignored): `matched_null_csv_gc_n500_downloads/`,
  `random_null_100_outputs_jaspar2024_nmotifs15/`, `pipeline_output/`, `pipeline_outputs_random_null/`,
  `matched_null_windows/`. These can be re-downloaded from NCGR with the `_download_*` scripts.
- Unrelated course project: `docs/course_ir_tm/` (gitignored).

## Open items
- Deck slide 10 has stray in-image [2]/[3]/[4] labels that conflict with the footnote numbering.
- Strand-level content is for later work, not the BIBM paper or talk.
