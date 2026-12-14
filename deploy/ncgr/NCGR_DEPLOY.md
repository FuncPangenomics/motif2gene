# Motif2Gene on NCGR — Deployment (maintainers only)

For **running** the pipeline on an already-deployed server, users should read **`NCGR_RUN.md`** (upload that to the server, not this file).

Target host: `skylight.ncgr.org:42935`  
Target path: `/home/tvemuri/Motif2Gene`

**Security:** Never commit passwords. Use `NCGR_SSH_PASSWORD` env var or SSH keys.

---

## 1. What to put on the server

| Item | Server path |
|------|-------------|
| App code (`motif2gene/`, `app.py`, `run_pipeline.py`, …) | `/home/tvemuri/Motif2Gene/` |
| Region FASTAs | `data/input/regions/` |
| Yeast reference | `data/references/Yeast/reference.fasta` |
| Yeast GFF | `data/references/Yeast/annotations.gff` |
| User run guide | `README_NCGR.md` + `deploy/ncgr/NCGR_RUN.md` |
| Runner scripts | `deploy/ncgr/run_on_ncgr_native.sh`, `run_batch_ypethanol_native.sh`, `fix_streamlit_deps_ncgr.sh` |

NCGR skylight has **no Docker** — use native scripts only.

---

## 2. Stage yeast reference (Windows)

```powershell
cd C:\Users\sriha\OneDrive\Documents\DIS_SPRING
.\deploy\ncgr\stage_yeast_reference.ps1
```

Sources (Thesis paths):

- `S288C_reference_sequence_R64-2-1_20150113.fsa` → `reference.fasta`
- `saccharomyces_cerevisiae_R64-2-1_20150113.gff` → `annotations.gff`

Output: `deploy/ncgr/staging/references/Yeast/`

---

## 3. Upload bundle

### Option A — Python (full upload)

```powershell
$env:NCGR_SSH_PASSWORD = '...'
python deploy/ncgr/remote_setup_ncgr.py
```

### Option B — rsync script

```powershell
.\deploy\ncgr\rsync_to_ncgr.ps1
```

### Option C — Push docs + scripts only (after code is already there)

```powershell
$env:NCGR_SSH_PASSWORD = '...'
python deploy/ncgr/push_ncgr_playbook.py
```

---

## 4. Verify on server

```bash
ssh -p 42935 tvemuri@skylight.ncgr.org
cd /home/tvemuri/Motif2Gene
ls README_NCGR.md deploy/ncgr/NCGR_RUN.md
ls data/input/regions/ data/references/Yeast/
chmod +x deploy/ncgr/*.sh
./deploy/ncgr/run_on_ncgr_native.sh TEST_RUN YPETHANOL_top200_FR.fa
```

Shared tools (read-only for users):

- Python: `/home/jm/sw/miniconda3/envs/memesuite/bin/python3`
- MEME: `/home/jm/meme/bin/`
- JASPAR fungi: `/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme`

---

## 5. Streamlit deps (first UI use on server)

Users run `bash deploy/ncgr/fix_streamlit_deps_ncgr.sh` once (NumPy 1.26 for old KVM CPUs). See `NCGR_RUN.md` §8.

---

## 6. Docker (other NCGR hosts only)

If Docker exists, see legacy `SETUP.md` sections on `docker-compose.ncgr.yml`. Skylight deployment is **native only**.

---

## 7. Files in this folder

| File | Role |
|------|------|
| `NCGR_RUN.md` | **End-user** run guide (put on server) |
| `NCGR_DEPLOY.md` | This file (maintainers, repo only) |
| `remote_setup_ncgr.py` | Full upload + staging |
| `push_ncgr_playbook.py` | Upload run guide + shell scripts |
| `rsync_to_ncgr.ps1` | Windows rsync/scp |
| `stage_yeast_reference.ps1` | Stage ref locally before upload |
| `run_on_ncgr_native.sh` | Single pipeline run |
| `run_batch_ypethanol_native.sh` | Six YPETHANOL runs |
| `fix_streamlit_deps_ncgr.sh` | UI dependencies |
