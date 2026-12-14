#!/usr/bin/env python3
"""Top-2 nearest genes with bedtools closest -D a signed distance.

Does not replace nearest_genes.bed. Distance sign follows bedtools
closest -D a: relative to the query (aligned region) strand.
Negative = gene is upstream of the region; positive = downstream;
zero = overlap. Same/opposite compares the region strand with the gene strand.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from motif2gene.bedtools_closest import filter_genes_only, parse_bed_file
from motif2gene.reference_store import YEAST_CHROM_MAPPING


def signed_distance_Da(query: dict, gene: dict) -> int:
    """bedtools closest -D a (sign relative to query strand)."""
    if query["end"] > gene["start"] and query["start"] < gene["end"]:
        dist = 0
    elif query["end"] <= gene["start"]:
        dist = gene["start"] - query["end"]
    else:
        dist = gene["end"] - query["start"]
    if query["strand"] == "-":
        dist = -dist
    return dist


def strand_relation(query_strand: str, gene_strand: str) -> str:
    if query_strand in {"+", "-"} and gene_strand in {"+", "-"}:
        return "same" if query_strand == gene_strand else "opposite"
    return "unknown"


def direction_vs_query(signed: int) -> str:
    if signed < 0:
        return "upstream"
    if signed > 0:
        return "downstream"
    return "overlap"


def closest_same_and_opposite(query: dict, genes: list[dict]) -> list[dict]:
    """Closest gene on the same strand, then closest on the opposite strand.

    Matches bedtools closest -s and closest -S, each with -D a and -k 1.
    priority 1 is the nearer of those two by absolute distance.
    """
    best: dict[str, tuple] = {}
    for index, gene in enumerate(genes):
        relation = strand_relation(query["strand"], gene["strand"])
        if relation not in {"same", "opposite"}:
            continue
        signed = signed_distance_Da(query, gene)
        candidate = (abs(signed), index, signed, gene, relation)
        current = best.get(relation)
        if current is None or candidate[:2] < current[:2]:
            best[relation] = candidate

    chosen = [best[key] for key in ("same", "opposite") if key in best]
    nearer = min((item[0] for item in chosen), default=None)
    rows = []
    for relation in ("same", "opposite"):
        item = best.get(relation)
        if item is None:
            rows.append(
                {
                    "strand_class": relation,
                    "priority": "",
                    "gene": "",
                    "gene_chrom": "",
                    "gene_start": "",
                    "gene_end": "",
                    "gene_strand": "",
                    "abs_distance_bp": "",
                    "signed_distance_Da": "",
                    "direction_vs_query": "",
                }
            )
            continue
        abs_dist, _index, signed, gene, _relation = item
        rows.append(
            {
                "strand_class": relation,
                "priority": 1 if abs_dist == nearer else 2,
                "gene": gene["name"],
                "gene_chrom": gene["chrom"],
                "gene_start": gene["start"],
                "gene_end": gene["end"],
                "gene_strand": gene["strand"],
                "abs_distance_bp": abs_dist,
                "signed_distance_Da": signed,
                "direction_vs_query": direction_vs_query(signed),
            }
        )
    return rows


def run_one(phenotype: str, aligned_bed: Path, reference_bed: Path, out_dir: Path) -> None:
    queries = parse_bed_file(str(aligned_bed))
    refs = parse_bed_file(str(reference_bed))
    if queries is None or refs is None:
        raise SystemExit(f"Missing BED for {phenotype}")
    genes = filter_genes_only(refs, gene_name_start="Y", gene_name_min_length=4)
    by_chrom: dict[str, list[dict]] = {}
    for gene in genes:
        by_chrom.setdefault(gene["chrom"], []).append(gene)

    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "closest_same_and_opposite_Da.csv"
    old_csv = out_dir / "top2_nearest_genes_Da.csv"
    if old_csv.is_file():
        old_csv.unlink()
    fields = [
        "phenotype",
        "region",
        "query_chrom",
        "query_start",
        "query_end",
        "query_strand",
        "strand_class",
        "priority",
        "gene",
        "gene_chrom",
        "gene_start",
        "gene_end",
        "gene_strand",
        "direction_vs_query",
        "signed_distance_Da",
        "abs_distance_bp",
    ]
    n = 0
    with out_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for query in queries:
            chrom = YEAST_CHROM_MAPPING.get(query["chrom"], query["chrom"])
            hits = closest_same_and_opposite(query, by_chrom.get(chrom, []))
            for hit in hits:
                writer.writerow(
                    {
                        "phenotype": phenotype,
                        "region": query["name"],
                        "query_chrom": query["chrom"],
                        "query_start": query["start"],
                        "query_end": query["end"],
                        "query_strand": query["strand"],
                        **hit,
                    }
                )
                n += 1
    print(f"{phenotype}: {len(queries)} regions, {n} rows -> {out_csv}")


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description="Top-2 nearest genes with bedtools -D a distance")
    ap.add_argument("--base", type=Path, default=ROOT / "pipeline_output")
    ap.add_argument("--out-root", type=Path, default=ROOT / "strand_nearest_Da")
    ap.add_argument(
        "--run",
        action="append",
        default=[],
        metavar="PHENOTYPE=RUN_DIR",
        help="Repeatable. Example: YPETHANOL=/data/output/YPETHANOL_top200_FR",
    )
    args = ap.parse_args()
    jobs = args.run or [
        f"YPETHANOL={args.base / 'YPETHANOL_top200_FR'}",
        f"YPACETATE={args.base / 'YPACETATE_top200_FR'}",
    ]
    for job in jobs:
        phenotype, run_dir = job.split("=", 1)
        run_path = Path(run_dir)
        run_one(
            phenotype,
            run_path / "aligned.bed",
            run_path / "reference.bed",
            args.out_root / phenotype,
        )


if __name__ == "__main__":
    main()
