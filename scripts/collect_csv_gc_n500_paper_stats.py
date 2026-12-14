#!/usr/bin/env python3
"""Copy paper-stat files for CSV+GC n500 nulls and write aggregate summaries."""
from __future__ import annotations

import csv
import json
import shutil
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "matched_null_csv_gc_n500_downloads"
OUT = ROOT / "matched_null_csv_gc_n500_paper_stats"

KEEP = [
    "run_summary.json",
    "TF_Closest_Genes_Report.csv",
    "tf_gene_mapping.txt",
    "FIMO_Q001_Closest_Genes_Report.csv",
    "FIMO_Q001_Hit_Level_Report.csv",
    "integrated_report.txt",
    "nearest_genes.bed",
]

BATCHES = [
    ("n200", SRC / "matched_null_csv_gc_n200" / "output"),
    ("n300_add", SRC / "matched_null_csv_gc_n300_add" / "output"),
]


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    rows = []
    copied = 0
    for batch, src_root in BATCHES:
        if not src_root.is_dir():
            raise SystemExit(f"missing {src_root}")
        for run_dir in sorted(src_root.iterdir()):
            if not run_dir.is_dir():
                continue
            summary_path = run_dir / "run_summary.json"
            if not summary_path.is_file():
                continue
            dest = OUT / "per_set" / batch / run_dir.name
            dest.mkdir(parents=True, exist_ok=True)
            for name in KEEP:
                src = run_dir / name
                if src.is_file():
                    shutil.copy2(src, dest / name)
                    copied += 1
            data = json.loads(summary_path.read_text(encoding="utf-8"))
            seed = int(run_dir.name.split("seed")[-1])
            rows.append(
                {
                    "batch": batch,
                    "set": run_dir.name,
                    "seed": seed,
                    "aligned": data.get("aligned_regions"),
                    "overlap": data.get("regions_with_overlap"),
                    "motifs": data.get("motifs_discovered"),
                    "tf_matches": data.get("tf_matches"),
                    "fimo_hits": data.get("fimo_hits"),
                    "fimo_unique_motifs": data.get("fimo_unique_motifs"),
                }
            )

    rows.sort(key=lambda r: r["seed"])
    with (OUT / "null500_per_set_stats.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    def agg(key: str) -> dict:
        vals = [r[key] or 0 for r in rows]
        return {
            "mean": round(statistics.mean(vals), 3),
            "median": statistics.median(vals),
            "min": min(vals),
            "max": max(vals),
            "nonzero": sum(v > 0 for v in vals),
        }

    n = len(rows)
    tf = [r["tf_matches"] or 0 for r in rows]
    fimo = [r["fimo_hits"] or 0 for r in rows]
    summary = {
        "n_sets": n,
        "files_copied": copied,
        "kept_basenames": KEEP,
        "aligned": agg("aligned"),
        "overlap": agg("overlap"),
        "motifs": agg("motifs"),
        "tf_matches": agg("tf_matches"),
        "fimo_hits": agg("fimo_hits"),
        "fimo_unique_motifs": agg("fimo_unique_motifs"),
        "tf_ge_60": sum(v >= 60 for v in tf),
        "tf_ge_30": sum(v >= 30 for v in tf),
        "fimo_ge_30": sum(v >= 30 for v in fimo),
        "fimo_ge_2": sum(v >= 2 for v in fimo),
        "emp_p_ethanol_tf_ge_60": (sum(v >= 60 for v in tf) + 1) / (n + 1),
        "emp_p_acetate_tf_ge_30": (sum(v >= 30 for v in tf) + 1) / (n + 1),
        "emp_p_ethanol_fimo_ge_30": (sum(v >= 30 for v in fimo) + 1) / (n + 1),
        "emp_p_acetate_fimo_ge_2": (sum(v >= 2 for v in fimo) + 1) / (n + 1),
        "model_ypethanol": {"aligned": 194, "overlap": 165, "tf": 60, "fimo_hits": 30},
        "model_ypacetate": {"aligned": 196, "overlap": 154, "tf": 30, "fimo_hits": 2},
    }
    (OUT / "null500_aggregate_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    md = [
        "# CSV+GC shared null (n=500) — paper stats",
        "",
        f"Sets: **{n}**",
        "",
        "| Metric | mean | median | min | max | nonzero |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, label in [
        ("aligned", "Aligned"),
        ("overlap", "Gene overlap"),
        ("motifs", "Motifs (E<=0.05)"),
        ("tf_matches", "Unique TF matches"),
        ("fimo_hits", "FIMO hits (q<=0.01)"),
        ("fimo_unique_motifs", "FIMO unique motifs"),
    ]:
        a = summary[key]
        md.append(
            f"| {label} | {a['mean']} | {a['median']} | {a['min']} | {a['max']} | {a['nonzero']} |"
        )
    md += [
        "",
        "## Empirical p vs case studies",
        "",
        f"- YPETHANOL TF 60: {summary['tf_ge_60']}/{n} nulls >= 60 → p = {summary['emp_p_ethanol_tf_ge_60']:.4f}",
        f"- YPACETATE TF 30: {summary['tf_ge_30']}/{n} nulls >= 30 → p = {summary['emp_p_acetate_tf_ge_30']:.4f}",
        f"- YPETHANOL FIMO 30: {summary['fimo_ge_30']}/{n} nulls >= 30 → p = {summary['emp_p_ethanol_fimo_ge_30']:.4f}",
        f"- YPACETATE FIMO 2: {summary['fimo_ge_2']}/{n} nulls >= 2 → p = {summary['emp_p_acetate_fimo_ge_2']:.4f}",
        "",
        "Per-set files are under `per_set/` (run_summary.json, TF reports, FIMO closest + hit-level, tf_gene_mapping, nearest_genes, integrated_report).",
    ]
    (OUT / "README.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {OUT}")
    print(f"sets={n} files_copied={copied}")
    print(json.dumps({k: summary[k] for k in summary if k not in {"kept_basenames"}}, indent=2))


if __name__ == "__main__":
    main()
