#!/usr/bin/env python3
"""Strand-aware gene neighbors: 4 records per region.

For every aligned region we report the closest gene in each of four slots:

    Same_Up     same strand as the region, upstream of it
    Same_Down   same strand as the region, downstream of it
    Opp_Up      opposite strand, upstream
    Opp_Down    opposite strand, downstream

Direction follows ``bedtools closest -D a``: it is relative to the region
strand. Upstream = gene lies 5' of the region (negative signed distance),
downstream = 3' (positive). A gene that overlaps the region has distance 0;
it is placed in Up or Down by comparing the gene midpoint with the region
midpoint in the region's orientation, and is flagged Overlap = Yes.

Each filled slot also gets a Rank (1-4) by absolute distance. Ties are broken
by same-strand first, then by midpoint distance. ``Rank1_Slot`` and
``Rank1_Gene`` name rank 1.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import defaultdict

from .bedtools_closest import filter_genes_only, parse_bed_file

SLOTS = (
    ("Same_Up", "same", "upstream"),
    ("Same_Down", "same", "downstream"),
    ("Opp_Up", "opposite", "upstream"),
    ("Opp_Down", "opposite", "downstream"),
)
# Region_Start/End and <slot>_Start/End are BED coordinates (0-based start, end exclusive).
# *_Start_1based = start + 1 (1-based inclusive, as in GFF/SGD/genome browsers; End is the same in both).
# Region_Chrom_Name = chromosome name used by the gene table (e.g. chrXII), via the chromosome mapping.
SLOT_FIELDS = ("Gene", "Start", "Start_1based", "End", "Strand", "Distance_bp", "Overlap", "Rank")
REGION_FIELDS = ("Region_ID", "Region_Chrom", "Region_Chrom_Name", "Region_Start",
                 "Region_Start_1based", "Region_End", "Region_Strand")
LOCATION_FIELDS = ("Location_Index", "Location_Count", "Is_Primary", "Alignment_Score", "Primary_MAPQ")
SUMMARY_FIELDS = ("Rank1_Slot", "Rank1_Gene")


def header() -> list[str]:
    cols = list(REGION_FIELDS) + list(LOCATION_FIELDS)
    for prefix, _, _ in SLOTS:
        cols.extend(f"{prefix}_{f}" for f in SLOT_FIELDS)
    cols.extend(SUMMARY_FIELDS)
    return cols


def neighbor_columns() -> list[str]:
    """Columns that are appended to other reports (everything except the region id)."""
    return [c for c in header() if c != "Region_ID"]


def _signed_distance(query: dict, gene: dict) -> int:
    """bedtools closest -D a: distance relative to the query strand."""
    if query["end"] > gene["start"] and query["start"] < gene["end"]:
        dist = 0
    elif query["end"] <= gene["start"]:
        dist = gene["start"] - query["end"]
    else:
        dist = gene["end"] - query["start"]
    return -dist if query["strand"] == "-" else dist


def _midpoint_delta(query: dict, gene: dict) -> float:
    """Gene midpoint minus region midpoint in the region's orientation."""
    delta = (gene["start"] + gene["end"]) / 2.0 - (query["start"] + query["end"]) / 2.0
    return -delta if query["strand"] == "-" else delta


def classify(query: dict, gene: dict):
    """Return (strand_relation, direction, signed_distance, overlaps, midpoint_gap)."""
    if query["strand"] not in {"+", "-"} or gene["strand"] not in {"+", "-"}:
        return None
    relation = "same" if query["strand"] == gene["strand"] else "opposite"
    signed = _signed_distance(query, gene)
    overlaps = (
        query["end"] > gene["start"] and query["start"] < gene["end"]
    )
    delta = _midpoint_delta(query, gene)
    if signed < 0:
        direction = "upstream"
    elif signed > 0:
        direction = "downstream"
    else:
        direction = "upstream" if delta < 0 else "downstream"
    return relation, direction, signed, overlaps, abs(delta)


def neighbors_for_region(query: dict, genes: list[dict], chrom_name: str | None = None) -> dict:
    """Return one output row (dict keyed by ``header()``) for a region."""
    row = {
        "Region_ID": query["name"],
        "Region_Chrom": query["chrom"],
        "Region_Chrom_Name": chrom_name if chrom_name is not None else query["chrom"],
        "Region_Start": query["start"],
        "Region_Start_1based": query["start"] + 1,
        "Region_End": query["end"],
        "Region_Strand": query["strand"],
        "Location_Index": query.get("location_index", 1),
        "Location_Count": query.get("location_count", 1),
        "Is_Primary": query.get("is_primary", "Yes"),
        "Alignment_Score": query.get("alignment_score", ""),
        "Primary_MAPQ": query.get("score", ""),
    }
    best: dict[tuple[str, str], tuple] = {}
    for index, gene in enumerate(genes):
        info = classify(query, gene)
        if info is None:
            continue
        relation, direction, signed, overlaps, gap = info
        key = (relation, direction)
        candidate = (abs(signed), gap, index, signed, overlaps, gene)
        current = best.get(key)
        if current is None or candidate[:3] < current[:3]:
            best[key] = candidate

    ranked = []
    for order, (prefix, relation, direction) in enumerate(SLOTS):
        item = best.get((relation, direction))
        if item is not None:
            abs_dist, gap = item[0], item[1]
            ranked.append(((abs_dist, 0 if relation == "same" else 1, gap, order), prefix))
    ranked.sort()
    rank_of = {prefix: i + 1 for i, (_, prefix) in enumerate(ranked)}

    for prefix, relation, direction in SLOTS:
        item = best.get((relation, direction))
        if item is None:
            for f in SLOT_FIELDS:
                row[f"{prefix}_{f}"] = ""
            continue
        _, _, _, signed, overlaps, gene = item
        row[f"{prefix}_Gene"] = gene["name"]
        row[f"{prefix}_Start"] = gene["start"]
        row[f"{prefix}_Start_1based"] = gene["start"] + 1
        row[f"{prefix}_End"] = gene["end"]
        row[f"{prefix}_Strand"] = gene["strand"]
        row[f"{prefix}_Distance_bp"] = signed
        row[f"{prefix}_Overlap"] = "Yes" if overlaps else "No"
        row[f"{prefix}_Rank"] = rank_of[prefix]

    if ranked:
        top = ranked[0][1]
        row["Rank1_Slot"] = top
        row["Rank1_Gene"] = row[f"{top}_Gene"]
    else:
        row["Rank1_Slot"] = ""
        row["Rank1_Gene"] = ""
    return row


def compute(query_bed, reference_bed, chrom_mapping=None, gene_name_start="Y",
            gene_name_min_length=4, gene_name_contains_any=None,
            gene_filter_keywords=None, locations_bed=None) -> list[dict]:
    """One row per region location.

    With ``locations_bed`` (aligned_locations.bed) every near-identical genome
    location of a region gets its own row; otherwise each region has one row
    from ``query_bed`` (the primary alignment).
    """
    chrom_mapping = chrom_mapping or {}
    if locations_bed and os.path.isfile(locations_bed):
        from .alt_locations import read_locations_bed
        queries = read_locations_bed(locations_bed)
    else:
        queries = parse_bed_file(query_bed)
    if queries is None:
        raise FileNotFoundError(f"Query BED not found: {query_bed}")
    refs = parse_bed_file(reference_bed)
    if refs is None:
        raise FileNotFoundError(f"Reference BED not found: {reference_bed}")
    genes = filter_genes_only(
        refs,
        gene_name_start=gene_name_start,
        gene_name_min_length=gene_name_min_length,
        gene_name_contains_any=gene_name_contains_any,
        gene_filter_keywords=gene_filter_keywords,
    )
    by_chrom: dict[str, list[dict]] = defaultdict(list)
    for gene in genes:
        by_chrom[chrom_mapping.get(gene["chrom"], gene["chrom"])].append(gene)
    return [
        neighbors_for_region(
            q, by_chrom.get(chrom_mapping.get(q["chrom"], q["chrom"]), []),
            chrom_name=chrom_mapping.get(q["chrom"], q["chrom"]),
        )
        for q in queries
    ]


def write_csv(rows: list[dict], output_csv: str) -> None:
    os.makedirs(os.path.dirname(output_csv) or ".", exist_ok=True)
    with open(output_csv, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header())
        writer.writeheader()
        writer.writerows(rows)


def load_by_region(csv_path: str | None) -> dict[str, list[dict]]:
    """Read a strand_neighbors CSV into {Region_ID: [one row per location]}.

    Rows keep file order, so the primary location (Location_Index 1) is first.
    Empty dict if the file is missing.
    """
    if not csv_path or not os.path.isfile(csv_path):
        return {}
    out: dict[str, list[dict]] = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as handle:
        for r in csv.DictReader(handle):
            out.setdefault(r["Region_ID"], []).append(r)
    return out


def alt_location_genes(csv_path: str | None) -> dict[str, list[str]]:
    """{Region_ID: [Rank1_Gene of every NON-primary genome location]}.

    Used to count the genes found at other near-identical copies of a region.
    Empty dict when the file is missing or no region has another location.
    """
    out: dict[str, list[str]] = {}
    for region, rows in load_by_region(csv_path).items():
        genes = [r["Rank1_Gene"] for r in rows
                 if r.get("Is_Primary", "Yes") != "Yes" and r.get("Rank1_Gene")]
        if genes:
            out[region] = genes
    return out


def run(query_bed, reference_bed, output_csv, chrom_mapping=None,
        gene_name_start="Y", gene_name_min_length=4,
        gene_name_contains_any=None, gene_filter_keywords=None,
        locations_bed=None) -> int:
    """Pipeline entry point. Writes ``output_csv`` and returns the row count."""
    print("Finding strand-aware gene neighbors (same/opposite x upstream/downstream)...")
    rows = compute(
        query_bed, reference_bed, chrom_mapping,
        gene_name_start, gene_name_min_length,
        gene_name_contains_any, gene_filter_keywords,
        locations_bed=locations_bed,
    )
    write_csv(rows, output_csv)
    filled = sum(1 for r in rows if r["Rank1_Gene"])
    regions = len({r["Region_ID"] for r in rows})
    print(
        f"Written {output_csv}; regions: {regions}, location rows: {len(rows)}, "
        f"with at least one neighbor: {filled}"
    )
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description="4-way strand-aware gene neighbors per region")
    ap.add_argument("--query-bed", required=True, help="aligned.bed")
    ap.add_argument("--reference-bed", required=True, help="reference.bed (genes)")
    ap.add_argument("--output", required=True, help="Output CSV")
    args = ap.parse_args()
    from .reference_store import YEAST_CHROM_MAPPING
    run(args.query_bed, args.reference_bed, args.output, YEAST_CHROM_MAPPING)
    return 0


if __name__ == "__main__":
    sys.exit(main())
