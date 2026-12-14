#!/usr/bin/env python3
"""Known-motif branch: FIMO hits -> genomic positions -> nearest genes -> CSV."""
from __future__ import annotations

import csv
import os
from collections import defaultdict

from .bedtools_closest import run as bedtools_run
from .meme_runner import run_fimo


def _q_label(q_threshold: float) -> str:
    # 0.01 -> Q001, 0.05 -> Q005, 0.1 -> Q010
    return f"Q{int(round(q_threshold * 100)):03d}"


def _load_aligned_regions(aligned_bed_path: str, chrom_mapping: dict) -> dict:
    by_region = {}
    with open(aligned_bed_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 6:
                continue
            chrom = fields[0]
            start = int(fields[1])
            end = int(fields[2])
            region = fields[3]
            strand = fields[5] if fields[5] in {"+", "-"} else "+"
            by_region[region] = {
                "chrom": chrom_mapping.get(chrom, chrom),
                "start": start,
                "end": end,
                "strand": strand,
            }
    return by_region


def _read_fimo_rows(fimo_tsv_path: str):
    with open(fimo_tsv_path, "r", encoding="utf-8") as f:
        lines = [ln for ln in f if ln.strip() and not ln.startswith("#")]
    if not lines:
        return []
    reader = csv.DictReader(lines, delimiter="\t")
    return list(reader)


def _project_to_genome(aligned, fimo_start: int, fimo_stop: int):
    """Convert region-local 1-based inclusive FIMO coordinates to genome BED coords."""
    if aligned["strand"] == "+":
        g_start = aligned["start"] + (fimo_start - 1)
        g_end = aligned["start"] + fimo_stop
    else:
        g_start = aligned["end"] - fimo_stop
        g_end = aligned["end"] - (fimo_start - 1)
    return g_start, g_end


def _combine_strands(region_strand: str, motif_strand: str) -> str:
    if motif_strand not in {"+", "-"}:
        return "."
    if region_strand == "+":
        return motif_strand
    return "+" if motif_strand == "-" else "-"


def _write_fimo_hits_bed(fimo_rows, aligned_by_region, bed_out):
    os.makedirs(os.path.dirname(bed_out) or ".", exist_ok=True)
    kept = 0
    with open(bed_out, "w", encoding="utf-8") as f:
        f.write(
            "#chrom\tchromStart\tchromEnd\tname\tscore\tstrand\tregion\tmotif_id\tmotif_alt_id\t"
            "fimo_start\tfimo_stop\tpvalue\tqvalue\n"
        )
        for row in fimo_rows:
            region = row.get("sequence_name", "")
            if region not in aligned_by_region:
                continue
            try:
                fimo_start = int(row["start"])
                fimo_stop = int(row["stop"])
                pval = float(row["p-value"])
                qval = float(row["q-value"])
            except (KeyError, TypeError, ValueError):
                continue
            aligned = aligned_by_region[region]
            g_start, g_end = _project_to_genome(aligned, fimo_start, fimo_stop)
            motif_id = row.get("motif_id", "")
            motif_alt = row.get("motif_alt_id", "")
            motif_strand = row.get("strand", "+")
            genome_strand = _combine_strands(aligned["strand"], motif_strand)
            name = f"{region}|{motif_id}|{fimo_start}-{fimo_stop}"
            f.write(
                f"{aligned['chrom']}\t{g_start}\t{g_end}\t{name}\t0\t{genome_strand}\t"
                f"{region}\t{motif_id}\t{motif_alt}\t{fimo_start}\t{fimo_stop}\t{pval}\t{qval}\n"
            )
            kept += 1
    return kept


def _build_final_csv(fimo_hits_bed, fimo_nearest_bed, csv_out):
    hits = {}
    with open(fimo_hits_bed, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 13:
                continue
            hit_name = fields[3]
            hits[hit_name] = {
                "region": fields[6],
                "motif_id": fields[7],
                "motif_alt_id": fields[8],
                "pvalue": float(fields[11]),
                "qvalue": float(fields[12]),
            }

    by_pair = defaultdict(lambda: {
        "hit_count": 0,
        "regions": set(),
        "best_pvalue": 1.0,
        "best_qvalue": 1.0,
    })
    with open(fimo_nearest_bed, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 14:
                continue
            hit_name = fields[3]
            gene = fields[9] if fields[9] else "."
            h = hits.get(hit_name)
            if not h:
                continue
            key = (h["motif_id"], h["motif_alt_id"], gene)
            agg = by_pair[key]
            agg["hit_count"] += 1
            agg["regions"].add(h["region"])
            agg["best_pvalue"] = min(agg["best_pvalue"], h["pvalue"])
            agg["best_qvalue"] = min(agg["best_qvalue"], h["qvalue"])

    rows = []
    for (motif_id, motif_alt_id, gene), agg in by_pair.items():
        tf_name = motif_alt_id or motif_id
        rows.append((
            motif_id,
            tf_name,
            gene,
            agg["hit_count"],
            len(agg["regions"]),
            agg["best_pvalue"],
            agg["best_qvalue"],
        ))
    rows.sort(key=lambda r: (r[6], -r[3], -r[4], r[0], r[2]))

    os.makedirs(os.path.dirname(csv_out) or ".", exist_ok=True)
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "Motif_ID",
            "TF_Name",
            "Nearest_Gene",
            "Hit_Count",
            "Unique_Region_Count",
            "Best_Pvalue",
            "Best_Qvalue",
        ])
        w.writerows(rows)
    return len(rows)


def _build_hit_level_csv(fimo_hits_bed, fimo_nearest_bed, csv_out):
    """Write one-row-per-hit report with genomic coordinates and nearest gene."""
    nearest = {}
    with open(fimo_nearest_bed, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 14:
                continue
            nearest[fields[3]] = {
                "gene": fields[9],
                "distance": fields[12],
                "overlap": fields[13],
            }

    rows = []
    with open(fimo_hits_bed, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 13:
                continue
            hit_name = fields[3]
            nn = nearest.get(hit_name, {"gene": ".", "distance": ".", "overlap": "No"})
            rows.append((
                fields[6],   # region
                fields[0],   # chrom
                int(fields[1]),
                int(fields[2]),
                fields[5],   # strand
                fields[7],   # motif_id
                fields[8],   # motif_alt_id
                int(fields[9]),
                int(fields[10]),
                float(fields[11]),
                float(fields[12]),
                nn["gene"],
                nn["distance"],
                nn["overlap"],
            ))
    rows.sort(key=lambda r: (r[10], r[0], r[1], r[2], r[5], r[11]))

    os.makedirs(os.path.dirname(csv_out) or ".", exist_ok=True)
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "Region_ID",
            "Genomic_Chrom",
            "Genomic_Start",
            "Genomic_End",
            "Genomic_Strand",
            "Motif_ID",
            "TF_Name",
            "Region_Local_Start",
            "Region_Local_End",
            "Pvalue",
            "Qvalue",
            "Nearest_Gene",
            "Distance",
            "Overlap",
        ])
        w.writerows(rows)
    return len(rows)


def run(cfg):
    """Execute known-motif FIMO branch and write q-threshold labeled reports."""
    q_threshold = float(os.environ.get("FIMO_Q_THRESHOLD", "0.01"))
    run_fimo(
        regions_fasta=cfg.regions_fasta,
        jaspar_db=cfg.jaspar_db,
        output_dir=cfg.fimo_output_dir,
        q_threshold=q_threshold,
    )
    aligned_by_region = _load_aligned_regions(cfg.aligned_bed_path, cfg.chrom_mapping)
    fimo_rows = _read_fimo_rows(cfg.fimo_tsv_path)
    kept_hits = _write_fimo_hits_bed(fimo_rows, aligned_by_region, cfg.fimo_hits_bed_path)
    print(f"[fimo] Retained {kept_hits} hits mapped to aligned regions")

    bedtools_run(
        query_bed=cfg.fimo_hits_bed_path,
        reference_bed=cfg.reference_bed,
        output_file=cfg.fimo_nearest_genes_bed_path,
        chrom_mapping=cfg.chrom_mapping,
    )
    qtag = _q_label(q_threshold)
    agg_csv = cfg.out(f"FIMO_{qtag}_Closest_Genes_Report.csv")
    row_count = _build_final_csv(cfg.fimo_hits_bed_path, cfg.fimo_nearest_genes_bed_path, agg_csv)
    print(f"[fimo] Wrote {agg_csv} with {row_count} rows")
    hit_level_csv = cfg.out(f"FIMO_{qtag}_Hit_Level_Report.csv")
    hit_rows = _build_hit_level_csv(
        cfg.fimo_hits_bed_path, cfg.fimo_nearest_genes_bed_path, hit_level_csv
    )
    print(f"[fimo] Wrote {hit_level_csv} with {hit_rows} rows")

