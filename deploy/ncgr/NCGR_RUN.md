# Motif2Gene on NCGR — How to run

Project path: **`/home/tvemuri/Motif2Gene`**  
SSH: `ssh -p 42935 tvemuri@skylight.ncgr.org`

Everything below assumes you are **already logged in** and the project is deployed. (Maintainers: see `NCGR_DEPLOY.md` in this folder.)

---

## 1. Login

```bash
ssh -p 42935 tvemuri@skylight.ncgr.org
cd /home/tvemuri/Motif2Gene
```

---

## 2. Important region files (location & naming)

The pipeline reads **one FASTA per run** from a fixed folder. You must use the correct path and filename before running §3.

### Where files live on NCGR

```text
/home/tvemuri/Motif2Gene/data/input/regions/
```

List what is available:

```bash
ls -lh data/input/regions/
```

Only `.fa` / `.fasta` files in this folder can be passed as the **second argument** to `run_on_ncgr_native.sh`.

### Naming convention (model top-200)

Use the **phenotype / condition prefix** from the attention model, then `_top200_FR.fa`:

```text
<PHENO>_top200_FR.fa
```

Examples:

| Phenotype | Important-regions FASTA filename |
|-----------|----------------------------------|
| Ethanol | `YPETHANOL_top200_FR.fa` |
| Acetate | `YPACETATE_top200_FR.fa` |
| Galactose | `YPGALACTOSE_top200_FR.fa` |
| YPD + 14°C | `YPD14_top200_FR.fa` |

These are the **top 200 important regions (FRs)** from the model for that condition — typically **200 sequences**, all the **same length** (e.g. **101 bp** for the YPETHANOL-trained windows).

### Naming convention (random null, optional)

For null/control comparisons:

```text
<PHENO>_top200_FR_random200_seed<SEED>.fa
```

Example: `YPETHANOL_top200_FR_random200_seed42.fa`  
Seeds (`42`, `137`, …) are **labels** for reproducibility, not pipeline parameters.

### Output folder name (first script argument)

Pick a **unique folder name** under `data/output/`. Recommended pattern:

```text
<PHENO>_top200_FR_nmotifs15          # model top-200
<PHENO>_rand200_seed42_nmotifs15     # random null
```

This is only a label for results — it does not have to match the FASTA name exactly, but matching names avoid confusion.

### FASTA format requirements

- Standard FASTA: one header line `>...` per sequence, then sequence lines.
- **Fixed width** for every region in that file (same bp length).
- Headers can be arbitrary (e.g. `>FR1`, `>FR54`); the pipeline does not require a specific header pattern.
- File must be readable on NCGR at `data/input/regions/<your_file>.fa`.

### Bringing a new phenotype to NCGR

If your phenotype is **not** in `ls data/input/regions/`, copy the FASTA from your workstation:

```bash
# On your laptop (example: acetate)
scp -P 42935 YPACETATE_top200_FR.fa \
  tvemuri@skylight.ncgr.org:/home/tvemuri/Motif2Gene/data/input/regions/
```

On the server, confirm:

```bash
ls -lh data/input/regions/YPACETATE_top200_FR.fa
```

**Source on a typical project PC:** top-200 FR exports per phenotype (e.g. `Top200Regions_35Pheno/` or repo root files like `YPETHANOL_top200_FR.fa`). The project manifest `batch_manifest_top200_35.csv` lists 35 phenotype names in the same `<PHENO>_top200_FR` style.

### What is pre-loaded today

Only **YPETHANOL** (+ its random nulls) are on the server by default:

| File | Role |
|------|------|
| `YPETHANOL_top200_FR.fa` | Model top-200 |
| `YPETHANOL_top200_FR_random200_seed42.fa` | Random null |
| `YPETHANOL_top200_FR_random200_seed137.fa` | Random null |
| `YPETHANOL_top200_FR_random200_seed256.fa` | Random null |
| `YPETHANOL_top200_FR_random200_seed999.fa` | Random null |
| `YPETHANOL_top200_FR_random200_seed2026.fa` | Random null |

Other phenotypes (e.g. `YPACETATE_top200_FR.fa`) must be uploaded before you run them.

---

## 3. One pipeline run

```bash
chmod +x deploy/ncgr/run_on_ncgr_native.sh

# Usage:
#   ./deploy/ncgr/run_on_ncgr_native.sh <output_folder_name> <fasta_filename>
#   <fasta_filename> must exist under data/input/regions/

./deploy/ncgr/run_on_ncgr_native.sh \
  YPETHANOL_top200_FR_nmotifs15 \
  YPETHANOL_top200_FR.fa
```

**Results:**

```text
data/output/YPETHANOL_top200_FR_nmotifs15/TF_Closest_Genes_Report.csv
data/output/YPETHANOL_top200_FR_nmotifs15/run_summary.json
```

Runtime: about **3–10 minutes** per run.

### Example — another phenotype

After `YPACETATE_top200_FR.fa` is in `data/input/regions/` (see §2):

```bash
./deploy/ncgr/run_on_ncgr_native.sh \
  YPACETATE_top200_FR_nmotifs15 \
  YPACETATE_top200_FR.fa
```

Results: `data/output/YPACETATE_top200_FR_nmotifs15/`

---

## 4. Run all YPETHANOL model + random-null replicates (6 runs)

Only works for the six YPETHANOL FASTAs already on disk:

```bash
chmod +x deploy/ncgr/run_batch_ypethanol_native.sh
./deploy/ncgr/run_batch_ypethanol_native.sh
```

**Background:**

```bash
mkdir -p logs
nohup ./deploy/ncgr/run_batch_ypethanol_native.sh > logs/batch.log 2>&1 &
tail -f logs/batch.log
```

For other phenotypes, run §3 once per FASTA (or write a small loop over your files).

---

## 5. Change number of MEME motifs

Default is **15**. Do not omit this — MEME 5.x otherwise finds only **1** motif.

```bash
MEME_NMOTIFS=15 ./deploy/ncgr/run_on_ncgr_native.sh RUN_NAME regions.fa
```

---

## 6. Download results (laptop)

```bash
scp -P 42935 -r tvemuri@skylight.ncgr.org:/home/tvemuri/Motif2Gene/data/output/MY_RUN_NAME ./
```

Or zip on the server:

```bash
cd data/output && tar -czf MY_RUN_NAME.tar.gz MY_RUN_NAME
```

---

## 7. Optional — web UI (Streamlit)

UI runs on the server at **127.0.0.1:8501** only. You need an SSH tunnel from your laptop.

### One-time (first UI use)

```bash
cd /home/tvemuri/Motif2Gene
bash deploy/ncgr/fix_streamlit_deps_ncgr.sh
```

### Start UI on NCGR

```bash
cd /home/tvemuri/Motif2Gene
fuser -k 8501/tcp 2>/dev/null || true
export PIPELINE_OUTPUT="$PWD/data/output" PIPELINE_DATA="$PWD/data"
export PATH="/home/jm/sw/miniconda3/envs/memesuite/bin:$HOME/.local/bin:$PATH"
nohup /home/jm/sw/miniconda3/envs/memesuite/bin/python3 -m streamlit run app.py \
  --server.port 8501 --server.address 127.0.0.1 --server.headless true \
  >>data/streamlit.log 2>&1 </dev/null &
```

Check: `ss -tln | grep 8501` · **Stop UI:** `fuser -k 8501/tcp`  
**Do not use** `pkill -f 'streamlit run app.py'` (it can kill your SSH session).

### Tunnel from your laptop (keep this terminal open)

```bash
ssh -p 42935 -L 8501:localhost:8501 tvemuri@skylight.ncgr.org
```

Browser: **http://localhost:8501** — runs list from `data/output/`.

---

## 8. Output files (per run)

```text
data/output/<RUN_NAME>/
├── TF_Closest_Genes_Report.csv
├── run_summary.json          # region / motif / TF counts
├── meme_output/
├── tomtom_output/
└── ...
```

Use `run_summary.json` to compare model top-200 vs random-null runs.

---

## 9. If something fails

| Symptom | What to try |
|---------|-------------|
| `No such file` for regions FASTA | Check `ls data/input/regions/` and filename matches arg 2 exactly (§2) |
| `meme: command not found` | `export PATH=/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:$PATH` |
| `No JASPAR database found` | Re-run via `run_on_ncgr_native.sh` |
| Only ~27 files in output | Set `MEME_NMOTIFS=15` (§5) |
| Streamlit NumPy `X86_V2` error | `bash deploy/ncgr/fix_streamlit_deps_ncgr.sh` |
| UI won’t open in browser | Start SSH tunnel (§7) |
| Low alignment on random FASTAs | Expected — many random windows are not yeast |

**Sanity check:**

```bash
ls data/input/regions/ data/references/Yeast/ data/output/
export PATH=/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:$PATH
which meme tomtom bowtie2
```

**SSH / account issues:** contact **NCGR support**.

---

## Cheat sheet

```bash
cd /home/tvemuri/Motif2Gene
ls data/input/regions/                    # important-region FASTAs (§2)
./deploy/ncgr/run_on_ncgr_native.sh \
  PHENO_top200_FR_nmotifs15 PHENO_top200_FR.fa
less data/output/PHENO_top200_FR_nmotifs15/run_summary.json
```
