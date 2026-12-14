#!/usr/bin/env python3
"""Compute empirical p and BH q for the 35-phenotype table."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NULL_CSV = ROOT / "matched_null_csv_gc_n500_paper_stats" / "null500_per_set_stats.csv"

PHENOS = [
    ("YPACETATE", 30),
    ("YPD14", 26),
    ("YPD40", 60),
    ("YPD42", 35),
    ("YPD6AU", 44),
    ("YPDANISO10", 48),
    ("YPDANISO20", 9),
    ("YPDANISO50", 60),
    ("YPDBENOMYL200", 58),
    ("YPDBENOMYL500", 47),
    ("YPDCAFEIN40", 35),
    ("YPDCAFEIN50", 20),
    ("YPDCHX05", 49),
    ("YPDCHX1", 53),
    ("YPDCUSO410MM", 40),
    ("YPDDMSO", 39),
    ("YPDETOH", 54),
    ("YPDFLUCONAZOLE", 57),
    ("YPDFORMAMIDE4", 37),
    ("YPDFORMAMIDE5", 47),
    ("YPDHU", 81),
    ("YPDKCL2M", 29),
    ("YPDLICL250MM", 39),
    ("YPDMV", 50),
    ("YPDNACL15M", 11),
    ("YPDNACL1M", 59),
    ("YPDNYSTATIN", 71),
    ("YPDSDS", 31),
    ("YPDSODIUMMETAARSENITE", 28),
    ("YPETHANOL", 60),
    ("YPGALACTOSE", 59),
    ("YPGLYCEROL", 51),
    ("YPRIBOSE", 52),
    ("YPSORBITOL", 60),
    ("YPXYLOSE", 45),
]


def main() -> None:
    tfs: list[int] = []
    with NULL_CSV.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            tfs.append(int(row["tf_matches"] or 0))
    n = len(tfs)
    m = len(PHENOS)
    rows = []
    for name, tf in PHENOS:
        r = sum(v >= tf for v in tfs)
        p = (r + 1) / (n + 1)
        rows.append({"name": name, "tf": tf, "r": r, "p": p})

    order = sorted(range(m), key=lambda i: (rows[i]["p"], rows[i]["name"]))
    q = [0.0] * m
    prev = 1.0
    for k in range(m - 1, -1, -1):
        i = order[k]
        rank = k + 1
        val = min(prev, rows[i]["p"] * m / rank)
        q[i] = min(val, 1.0)
        prev = q[i]

    for i, row in enumerate(rows):
        print(f"{row['name']}\t{row['p']:.6f}\t{q[i]:.6f}\t{q[i]:.3f}")


if __name__ == "__main__":
    main()
