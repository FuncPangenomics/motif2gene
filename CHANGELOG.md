# Changelog: post-publication expansion of Motif2Gene

The BIBM 2026 paper is published. Everything below was added afterwards. Nothing here is
needed to reproduce the paper: **paper-compatible mode** (below) reproduces the published
reports byte for byte, and the git tag `bibm26-paper` marks the reference code.

## 1. How to reproduce the paper numbers

| Way | How |
|---|---|
| Re-run a pipeline in paper mode | `python run_pipeline.py ... --paper-mode` or set `M2G_LEGACY_PAPER_MODE=1` (Docker/NCGR) |
| Regenerate reports of a finished run | `python scripts/add_strand_neighbors_to_run.py RUN_DIR --paper-mode` |
| Use the exact old code | `git checkout bibm26-paper` |
| Prove paper mode still matches | `python scripts/verify_paper_mode.py [RUN_DIR] --with-fimo-fixture` (exit 0 = identical) |

`bibm26-paper` points at commit `7660535`, the last pushed commit before this expansion. It is the
repository state the expansion started from; it is not proven to be byte-identical to what ran on
NCGR for the paper. If exact provenance matters, diff it against
`/home/tvemuri/Motif2Gene/motif2gene` on NCGR and move the tag if they differ.

**What paper mode does**
- one genome location per region (no Bowtie2 `-k` pass, no alternative locations);
- the original region parsing of `meme.txt` (counts as in the paper-era reports; see 4.5);
- FIMO reports without the added strand/location columns and counting the primary location only;
- the new files that are purely additive (`strand_neighbors.csv`, `Region_Strand_Neighbors_Report.csv`,
  `aligned_locations.bed`) are still written; they do not feed any paper-era report.

**Unaffected by any change below** (so paper numbers built from them cannot move): Bowtie2 primary
alignment (`aligned.bed`), `nearest_genes.bed`, MEME / TOMTOM / FIMO raw outputs, the number of
aligned regions, MEME motifs, TOMTOM Target_IDs and raw FIMO hits, and the random-null statistics.
The paper-era numbers that *could* differ in default mode are the ones derived from
`TF_Closest_Genes_Report.csv`, `integrated_report.txt` and the FIMO closest-genes report
(per-gene region counts, which genes are listed for a TF).

## 2. Verification done

- Paper mode vs the `bibm26-paper` code, byte for byte: `integrated_report.txt`, `tf_gene_mapping.txt`,
  `TF_Closest_Genes_Report.csv` on the local YPETHANOL run (194 aligned regions), and both FIMO reports
  on a small synthetic hit set. All identical.
- 4-slot strand neighbors: the rank-1 gene equals the earlier `strand_nearest_Da` priority-1 gene in
  194/194 (YPETHANOL) and 196/196 (YPACETATE) regions.
- Alternative-location logic and per-location FIMO projection: tested on a synthetic multi-mapping SAM
  (shifted duplicate ignored, weak copy dropped, exact reverse-strand copy and 1-mismatch copy kept,
  hit coordinates projected correctly on the reverse strand).
- Streamlit results tab: renders, filters and downloads tested with `streamlit.testing`.

- Real Bowtie2 2.4.4 `-k 10` (Docker image `dis_spring-motif2gene`) on all 45 local runs
  (`docs/alt_location_survey_local_runs.tsv`; input FASTA rebuilt from each `aligned.sam`):
  - YPETHANOL and YPACETATE: **0** regions with an alternative location. Every read has exactly one
    alignment even with `-k 10`. The few low-MAPQ regions (YPETHANOL: 5) are gapped single-locus
    alignments (e.g. `92M5I4M`), not multi-copy hits: low MAPQ alone does not mean multi-mapping.
  - Other phenotypes do have multi-location regions, e.g. YPDKCL2M 80/174 regions (up to the `-k 10`
    cap), YPDNYSTATIN 33/156, YPDBENOMYL200 and YPDHU 12 each. These are typically repeat/subtelomeric
    copies (e.g. KCl FR1 = exact copy on chrI:217455 and chrVIII:538057).
  - The 5 YPETHANOL random-null runs show 2-8 such regions each; the random-null statistics predate this
    work and were not recomputed.
- End-to-end retrofit with real Bowtie2 on a copy of YPDKCL2M: 174 regions -> 270 location rows in
  `strand_neighbors.csv` and `Region_Strand_Neighbors_Report.csv`; all reports regenerated without error;
  `TF_Closest_Genes_Report.csv` 164 -> 161 rows, total `Region_Count` 2907 -> 1409 (count fix plus the
  added locations).

- Full `run_pipeline.py --run-mode skip_motifs` run in Docker (real Bowtie2 + real FIMO, JASPAR 2024 fungi)on YPDKCL2M inputs, default mode and `--paper-mode`: both complete; default writes 270 location rows,
paper mode 174 (primary only, no `-k` pass, FIMO reports tagged 'paper-compatible mode').

**Still not verified with real data:** FIMO hits falling in multi-location regions. In that run FIMO
returned only 5 hits at q<=0.01, none in a multi-location region, so the per-location projection of FIMO
hits is covered only by the synthetic fixture. NCGR runs have not been retrofitted.

## 3. New columns (dictionary)

Per region location (`strand_neighbors.csv`, `Region_Strand_Neighbors_Report.csv`, appended to the
FIMO hit-level report):

| Column | Meaning |
|---|---|
| `Region_ID`, `Region_Chrom`, `Region_Start`, `Region_End`, `Region_Strand` | Where the region aligned (BED: 0-based start, exclusive end; chromosome as in the alignment, e.g. `ref|NC_001144|`) |
| `Region_Chrom_Name` | Same chromosome in the gene-table naming (e.g. `chrXII`), via the chromosome mapping |
| `Region_Start_1based`, `<slot>_Start_1based` | BED start + 1 (1-based inclusive, as in GFF/SGD/genome browsers). The end coordinate is identical in both conventions. The 0-based `*_Start` columns are kept. Added after the first push; absent from the earliest strand_neighbors files |
| `Location_Index`, `Location_Count`, `Is_Primary` | Which genome location this row is (1 = primary alignment) and how many near-identical locations exist |
| `Alignment_Score` | Bowtie2 `AS:i` of this location (0 = perfect); blank if no `-k` pass |
| `Primary_MAPQ` | MAPQ of the primary alignment (42 = unique best hit, 0-1 = equally good alternatives) |
| `Same_Up_*`, `Same_Down_*`, `Opp_Up_*`, `Opp_Down_*` | Closest gene on the same / opposite strand as the region, upstream / downstream of it. Fields: `Gene`, `Start`, `Start_1based`, `End`, `Strand` (gene coordinates, BED), `Distance_bp` (signed, `bedtools -D a`: negative = upstream, 0 = overlap), `Overlap` (Yes/No), `Rank` (1-4 by absolute distance; ties: same strand first, then midpoint gap) |
| `Rank1_Slot`, `Rank1_Gene` | The nearest of the four |

Rules: direction is relative to the region strand. A gene overlapping the region has distance 0 and is
placed upstream/downstream by gene midpoint vs region midpoint in the region's orientation, flagged
`Overlap = Yes`. Only genes named `Y*` longer than 4 characters are considered (same filter as the
original nearest-gene step).

New files: `aligned_locations.bed`, `aligned_all.sam` (Bowtie2 `-k` output), `strand_neighbors.csv`,
`Region_Strand_Neighbors_Report.csv`.

## 4. Changes

### 4.1 Strand-aware gene neighbors (additive)
`motif2gene/strand_neighbors.py`; pipeline step "Finding strand-aware gene neighbors". Four records
per region instead of one. Does not change `nearest_genes.bed`. Supersedes the standalone
`scripts/strand_nearest_Da.py` (kept; its results are reproduced by rank 1).

### 4.2 Alternative genome locations
`motif2gene/alt_locations.py`, `bowtie2_runner.align_multi`; pipeline step "Finding alternative genome
locations". Bowtie2 by default keeps one alignment per region, so a region that also fits elsewhere
had only one (arbitrarily chosen) location. A second pass `bowtie2 -k 10` lists other locations; one is reported
when its alignment score is within 12 of the best (about 2 mismatches at the default penalty of 6) and
it does not overlap an already listed site by half or more. The primary alignment is never changed.
Falls back to primary-only (with a message) if the `-k` pass fails.

### 4.3 Per-location rows in detail reports
`strand_neighbors.csv`, `Region_Strand_Neighbors_Report.csv` and `FIMO_*_Hit_Level_Report.csv` have one
row per region location (FIMO: per hit per location). FIMO hits are projected onto each alternative
location (using the region's local coordinates and that location's strand) and get their own nearest
gene. Rows of the primary location keep their original values.

### 4.4 Summary reports include all locations
- `FIMO_*_Closest_Genes_Report.csv`: counts every hit at every location. `Hit_Count` = hit x location
  instances, `Unique_Region_Count` = distinct regions, new `Unique_Location_Count`.
- `integrated_report.txt`, `tf_gene_mapping.txt`, `TF_Closest_Genes_Report.csv`: the gene of every
  non-primary location (its `Rank1_Gene`) is counted in addition to the primary gene; the integrated
  region table gets an `Alt_Location_Genes` column. `Region_Count` therefore means region-location
  links, not unique regions, when a region has several locations.

### 4.5 Region counting fix in MEME parsing (bug fix; changes numbers)
`interpret_meme_tomtom_genes.parse_meme_txt` and `map_tomtom_tfs_to_genes.parse_meme_motif_to_regions`
read region IDs from `FR...` lines of `meme.txt`. Two problems:
1. Each region appears three times per motif, so counts were 3x too high (MEME-1 had `sites = 56`, report
   said 168).
2. The final "SUMMARY OF MOTIFS / Combined block diagrams" section lists every region and was credited
   to the last motif (MEME-15: `sites = 13`, counted 200 regions).

Now each region is counted once per motif and the summary section is ignored; every motif's region
count equals MEME's `sites =` (checked on all 15 YPETHANOL motifs). Effect on the local YPETHANOL run:
`TF_Closest_Genes_Report.csv` goes from 512 to 97 TF-gene rows (the old report attached all 200 regions'
genes to the last motif's TFs); most `Region_Count` values drop by a factor of 3. This does NOT touch
motif counts, TOMTOM matches or FIMO hits. Paper mode keeps the old behaviour.

### 4.6 App (Streamlit) and CLI
- Results tab: "Strand-aware gene neighbors" (compact and full views, slot filter, gene search,
  multi-location filter and notice, CSV download).
- Progress step list now matches the pipeline (FIMO, alternative locations and strand-neighbor steps were
  missing).
- `run_pipeline.py --paper-mode`; `PipelineConfig.legacy_paper_mode` (env `M2G_LEGACY_PAPER_MODE`).

### 4.7 Motif-instance report (additive, new file)
`Motif_Instance_Neighbors_Report.csv` (module `motif2gene/motif_instances.py`) has one row per motif occurrence: every MEME site
(from `sites sorted by position p-value` in meme.txt) and every FIMO hit, at every genome location of its region.
Columns: Source, motif (MEME consensus + MEME-n, or JASPAR id + TF name), TOMTOM TF matches, region, location,
local site start/end (1-based), site sequence, p-value (q-value for FIMO), the instance's own genome position
(chromosome, BED start, 1-based start, end, strand), the motif strand within the region, and the 4 slots
(same/opposite strand x upstream/downstream: gene, coordinates, signed distance, overlap, rank) plus Rank1_Slot / Rank1_Gene.
Unlike the region reports, the slots here are measured from the instance interval, in the instance's orientation.
MEME ran on the given strand only, so a MEME site has its region's orientation; FIMO hits can be on either strand.
Checked in Docker on YPDKCL2M: FIMO primary instance coordinates equal `fimo_hits.bed` for all hits; no instance lies
outside its region location; default mode 748 MEME + 5 FIMO rows, paper mode (primary only) 440 + 5.
Sites in regions that did not align to the genome are skipped (no position). Instances are clamped to the aligned
region, because gapped alignments (indels) make the linear local-to-genome projection a few bp off (same as FIMO).

Streamlit Results tab, section "Motif instances and their nearest genes" (charts in `motif2gene/instance_charts.py`):
filters (source, primary location only, motif) and four views - Locus view (genome-browser style: one lane per
motif instance with strand arrows, then one lane per slot with the nearest gene, distance and rank; yellow = nearest
of the four; pick region and genome location), Nearest-gene slots (motif x slot heatmap), Distances (per motif),
Top genes (stacked by motif). Checked with Streamlit AppTest (no exceptions, filters and region/location switching)
and by rendering the charts from the real YPDKCL2M data. Note: multi-copy regions (e.g. subtelomeric Y' elements:
YAR060C / YHR212C) dominate "Top genes" unless "Primary location only" is ticked.

### 4.8 Retrofit tool
`scripts/add_strand_neighbors_to_run.py` adds all of the above (including the motif-instance report) to a finished run without re-running
MEME/TOMTOM/FIMO. It overwrites the aggregate reports unless `--keep-aggregates` (writes
`*_all_locations` copies instead). `--paper-mode` regenerates them as published.

## 5. Known limitations / choices
- In the FIMO hit-level report the 4 slots describe the whole region at that location, not the individual hit;
  use Motif_Instance_Neighbors_Report.csv for slots measured from the hit itself (section 4.7).
- Alternative locations are limited by `-k 10` and the score gap of 12; change `--k` /
  `alt_locations.DEFAULT_MAX_SCORE_GAP` to be stricter or looser. Some regions hit the cap of 10
  (repeat families can have more copies), so their location list is truncated.
- Bowtie2 `-k` reports MAPQ 255 for its alignments, so per-location MAPQ is not available; only the
  primary alignment's MAPQ (`Primary_MAPQ`) and the alignment score are reported.
- The random-null statistics date from before this expansion and are not recomputed here.
