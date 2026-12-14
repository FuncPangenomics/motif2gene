#!/usr/bin/env python3
"""Local Motif2Gene batch: 100 phenotype-independent nulls + 2 models (nmotifs15, JASPAR2024)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\Users\sriha\OneDrive\Documents\DIS_SPRING")
REFS = ROOT / "deploy" / "ncgr" / "staging" / "references" / "Yeast"
NULL_INPUT = ROOT / "random_null_100_model_input"
PHENO_DIR = Path(r"C:\Users\sriha\OneDrive\Documents\Top200Regions_35Pheno")
OUT = ROOT / "random_null_100_outputs_jaspar2024_nmotifs15"
LOG = OUT / "batch_progress.log"
SUMMARY_CSV = OUT / "null100_summary.csv"
IMAGE = "dis_spring-motif2gene:latest"
JASPAR = "/opt/jaspar/JASPAR2024_CORE_fungi.meme"
MEME_NMOTIFS = "15"


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def done(run_name: str) -> bool:
    summary = OUT / run_name / "run_summary.json"
    report = OUT / run_name / "TF_Closest_Genes_Report.csv"
    return summary.is_file() and report.is_file()


def docker_run(regions_host: Path, run_name: str, host_label: str) -> int:
    if done(run_name):
        log(f"[SKIP] {run_name}")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    # Mount parent of regions so one docker volume covers nulls + phenotypes
    regions_parent = regions_host.parent
    cmd = [
        "docker",
        "run",
        "--rm",
        "-e",
        f"MEME_NMOTIFS={MEME_NMOTIFS}",
        "-v",
        f"{ROOT}:/app",
        "-v",
        f"{REFS}:/refs:ro",
        "-v",
        f"{regions_parent}:/regions:ro",
        "-v",
        f"{OUT}:/out",
        IMAGE,
        "python",
        "/app/run_pipeline.py",
        "--regions-fasta",
        f"/regions/{regions_host.name}",
        "--reference-fasta",
        "/refs/reference.fasta",
        "--gff",
        "/refs/annotations.gff",
        "--jaspar-db",
        JASPAR,
        "--output-dir",
        "/out",
        "--name",
        run_name,
    ]
    log(f"[START] {run_name} ({host_label})")
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.time() - t0
    run_log = OUT / f"{run_name}.docker.log"
    run_log.write_text(
        (proc.stdout or "") + "\n---STDERR---\n" + (proc.stderr or ""),
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0 and not done(run_name):
        log(f"[FAIL] {run_name} exit={proc.returncode} elapsed={elapsed:.0f}s log={run_log}")
        return proc.returncode
    log(f"[DONE] {run_name} elapsed={elapsed:.0f}s")
    return 0


def collect_summaries() -> None:
    rows = []
    for path in sorted(OUT.glob("*/run_summary.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "run": path.parent.name,
                "aligned": data.get("aligned_regions"),
                "overlap": data.get("regions_with_overlap"),
                "motifs": data.get("motifs_discovered"),
                "tf_matches": data.get("tf_matches"),
                "alignment_pct": data.get("alignment_pct"),
                "gene_overlap_pct": data.get("gene_overlap_pct"),
            }
        )
    if not rows:
        return
    with SUMMARY_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    log(f"[SUMMARY] wrote {SUMMARY_CSV} ({len(rows)} rows)")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((NULL_INPUT / "metadata.json").read_text(encoding="utf-8"))
    seeds = meta["seeds"]
    jobs: list[tuple[Path, str, str]] = []

    for seed in seeds:
        fasta = NULL_INPUT / f"random200_seed{seed}.fa"
        if not fasta.is_file():
            log(f"[MISSING] {fasta}")
            continue
        jobs.append((fasta, f"random200_seed{seed}_nmotifs15_j2024", f"null seed={seed}"))

    for pheno in ("YPETHANOL", "YPACETATE"):
        fasta = PHENO_DIR / f"{pheno}_top200_FR.fa"
        if not fasta.is_file():
            log(f"[MISSING] {fasta}")
            continue
        jobs.append((fasta, f"{pheno}_top200_FR_nmotifs15_j2024", f"model {pheno}"))

    log(f"Batch start: {len(jobs)} jobs (100 nulls + models), image={IMAGE}")
    failures = 0
    for fasta, run_name, label in jobs:
        code = docker_run(fasta, run_name, label)
        if code != 0:
            failures += 1
        collect_summaries()

    collect_summaries()
    log(f"Batch end: failures={failures}/{len(jobs)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
