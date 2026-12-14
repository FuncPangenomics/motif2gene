# Motif2Gene on NCGR

**How to run the pipeline:** read

```text
deploy/ncgr/NCGR_RUN.md
```

```bash
ssh -p 42935 tvemuri@skylight.ncgr.org
cd /home/tvemuri/Motif2Gene
less deploy/ncgr/NCGR_RUN.md
```

**Quick start:**

```bash
ls data/input/regions/   # important-region FASTAs must be here (see NCGR_RUN.md §2)
./deploy/ncgr/run_on_ncgr_native.sh YPETHANOL_top200_FR_nmotifs15 YPETHANOL_top200_FR.fa
```

Results: `data/output/YPETHANOL_top200_FR_nmotifs15/`

Other phenotypes: upload `<PHENO>_top200_FR.fa` to `data/input/regions/`, then use that filename as the second argument.

---

Deployment / upload instructions are for maintainers only (`deploy/ncgr/NCGR_DEPLOY.md` in the git repo).
