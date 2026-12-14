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


def _genes_by_chrom(reference_bed, chrom_mapping):
    from .bedtools_closest import filter_genes_only, parse_bed_file
    refs = parse_bed_file(reference_bed) or []
    genes = filter_genes_only(refs, gene_name_start="Y", gene_name_min_length=4)
    out = defaultdict(list)
    for g in genes:
        out[chrom_mapping.get(g["chrom"], g["chrom"])].append(g)
    return out


def _nearest_gene(chrom, start, end, genes_by_chrom):
    """Same rule as bedtools_closest: an overlapping gene wins, else the nearest."""
    from .bedtools_closest import calc_dist
    region = {"start": start, "end": end}
    best, best_dist, best_overlap = None, float("inf"), False
    for gene in genes_by_chrom.get(chrom, []):
        dist, overlap = calc_dist(region, gene)
        if overlap:
            if not best_overlap or dist < best_dist:
                best, best_dist, best_overlap = gene, dist, True
        elif not best_overlap and dist < best_dist:
            best, best_dist, best_overlap = gene, dist, False
    if best is None:
        return ".", ".", "No"
    return best["name"], best_dist, "Yes" if best_overlap else "No"


def _project_hit_to_location(primary_strand, genomic_strand, local_start, local_stop,
                             srow, genes_by_chrom, chrom_mapping):
    """Place a FIMO hit on another genome location of its region.

    Returns (chrom, start, end, strand, gene, distance, overlap).
    """
    loc = {
        "strand": srow["Region_Strand"],
        "start": int(srow["Region_Start"]),
        "end": int(srow["Region_End"]),
    }
    relative_strand = _combine_strands(primary_strand, genomic_strand)
    g_start, g_end = _project_to_genome(loc, local_start, local_stop)
    chrom = chrom_mapping.get(srow["Region_Chrom"], srow["Region_Chrom"])
    gene, dist, overlap = _nearest_gene(chrom, g_start, g_end, genes_by_chrom)
    return chrom, g_start, g_end, _combine_strands(loc["strand"], relative_strand), gene, dist, overlap


def _read_hit_rows(fimo_hits_bed, fimo_nearest_bed):
    """One tuple per FIMO hit at its primary location, sorted by q-value.

    (region, chrom, start, end, strand, motif_id, motif_alt_id, local_start,
     local_end, pvalue, qvalue, nearest_gene, distance, overlap)
    """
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
    return rows


def _expand_hit_rows(rows, strand_rows, genes_by_chrom, chrom_mapping):
    """Yield (output_row, strand_row) for every hit at every genome location.

    The primary location keeps the original row. Other locations (from
    aligned_locations.bed via strand_neighbors.csv) get the hit projected
    onto them with their own nearest gene; they are skipped when no gene
    annotation is available.
    """
    for r in rows:
        locs = strand_rows.get(r[0]) or [{}]
        for srow in locs:
            if not srow or srow.get("Is_Primary", "Yes") == "Yes":
                yield list(r), srow
                continue
            if genes_by_chrom is None:
                continue
            primary_strand = locs[0].get("Region_Strand", "+")
            chrom, g_start, g_end, strand, gene, dist, overlap = _project_hit_to_location(
                primary_strand, r[4], r[7], r[8], srow, genes_by_chrom, chrom_mapping,
            )
            yield [
                r[0], chrom, g_start, g_end, strand,
                r[5], r[6], r[7], r[8], r[9], r[10], gene, dist, overlap,
            ], srow


def _build_aggregate_all_locations(rows, strand_rows, genes_by_chrom, chrom_mapping, csv_out):
    """FIMO closest-genes report counting every hit at every genome location.

    Same columns as the classic report plus Unique_Location_Count.
    Hit_Count counts hit x location instances; Unique_Region_Count counts regions.
    """
    by_pair = defaultdict(lambda: {
        "hit_count": 0, "regions": set(), "locations": set(),
        "best_pvalue": 1.0, "best_qvalue": 1.0,
    })
    for out, srow in _expand_hit_rows(rows, strand_rows, genes_by_chrom, chrom_mapping):
        key = (out[5], out[6], out[11] if out[11] else ".")
        agg = by_pair[key]
        agg["hit_count"] += 1
        agg["regions"].add(out[0])
        agg["locations"].add((out[0], srow.get("Location_Index", "1") if srow else "1"))
        agg["best_pvalue"] = min(agg["best_pvalue"], out[9])
        agg["best_qvalue"] = min(agg["best_qvalue"], out[10])
    agg_rows = []
    for (motif_id, motif_alt_id, gene), agg in by_pair.items():
        agg_rows.append((
            motif_id, motif_alt_id or motif_id, gene, agg["hit_count"],
            len(agg["regions"]), len(agg["locations"]),
            agg["best_pvalue"], agg["best_qvalue"],
        ))
    agg_rows.sort(key=lambda r: (r[7], -r[3], -r[4], r[0], r[2]))
    os.makedirs(os.path.dirname(csv_out) or ".", exist_ok=True)
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Motif_ID", "TF_Name", "Nearest_Gene", "Hit_Count", "Unique_Region_Count",
                    "Unique_Location_Count", "Best_Pvalue", "Best_Qvalue"])
        w.writerows(agg_rows)
    return len(agg_rows)


def _build_hit_level_csv(fimo_hits_bed, fimo_nearest_bed, csv_out, strand_csv=None,
                         reference_bed=None, chrom_mapping=None):
    """Write the per-hit report with genomic coordinates and nearest gene.

    When ``strand_csv`` (strand_neighbors.csv) exists, the 4 strand-aware gene
    records of the hit's region (same/opposite x upstream/downstream, with
    coordinates, overlap and rank) are appended as columns.

    A region that fits several genome locations gets one row per hit per
    location: the hit is projected onto each location and its own nearest gene
    is looked up (needs ``reference_bed``). Location_Index 1 is the primary
    alignment, which keeps the original values.
    """
    from .strand_neighbors import load_by_region, neighbor_columns
    chrom_mapping = chrom_mapping or {}
    strand_rows = load_by_region(strand_csv)
    extra_cols = neighbor_columns() if strand_rows else []
    needs_alt = any(len(v) > 1 for v in strand_rows.values())
    genes_by_chrom = _genes_by_chrom(reference_bed, chrom_mapping) if (needs_alt and reference_bed) else None
    rows = _read_hit_rows(fimo_hits_bed, fimo_nearest_bed)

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
        ] + extra_cols)
        written = 0
        for out, srow in _expand_hit_rows(rows, strand_rows, genes_by_chrom, chrom_mapping):
            w.writerow(out + [srow.get(c, "") for c in extra_cols])
            written += 1
    return written


def build_reports(fimo_hits_bed, fimo_nearest_bed, agg_csv, hit_level_csv,
                  strand_csv=None, reference_bed=None, chrom_mapping=None, legacy=False):
    """Write the two FIMO gene reports. Returns (aggregate_rows, hit_level_rows).

    legacy=True reproduces the published (BIBM 2026) reports exactly: primary
    genome location only and no strand/location columns. Otherwise every hit at
    every near-identical genome location is counted and the strand-aware
    columns are appended.
    """
    chrom_mapping = chrom_mapping or {}
    if legacy:
        n_agg = _build_final_csv(fimo_hits_bed, fimo_nearest_bed, agg_csv)
        n_hit = _build_hit_level_csv(fimo_hits_bed, fimo_nearest_bed, hit_level_csv)
        return n_agg, n_hit

    from .strand_neighbors import load_by_region
    strand_rows = load_by_region(strand_csv)
    needs_alt = any(len(v) > 1 for v in strand_rows.values())
    genes_by_chrom = _genes_by_chrom(reference_bed, chrom_mapping) if (needs_alt and reference_bed) else None
    rows = _read_hit_rows(fimo_hits_bed, fimo_nearest_bed)
    n_agg = _build_aggregate_all_locations(rows, strand_rows, genes_by_chrom, chrom_mapping, agg_csv)
    n_hit = _build_hit_level_csv(
        fimo_hits_bed, fimo_nearest_bed, hit_level_csv, strand_csv=strand_csv,
        reference_bed=reference_bed, chrom_mapping=chrom_mapping,
    )
    return n_agg, n_hit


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
    hit_level_csv = cfg.out(f"FIMO_{qtag}_Hit_Level_Report.csv")
    row_count, hit_rows = build_reports(
        cfg.fimo_hits_bed_path, cfg.fimo_nearest_genes_bed_path, agg_csv, hit_level_csv,
        strand_csv=cfg.strand_neighbors_csv,
        reference_bed=cfg.reference_bed, chrom_mapping=cfg.chrom_mapping,
        legacy=cfg.legacy_paper_mode,
    )
    mode = " (paper-compatible mode)" if cfg.legacy_paper_mode else ""
    print(f"[fimo] Wrote {agg_csv} with {row_count} rows{mode}")
    print(f"[fimo] Wrote {hit_level_csv} with {hit_rows} rows{mode}")

