#!/usr/bin/env python3
"""Alternative genome locations for each region.

The primary alignment (aligned.bed, Bowtie2 default: one alignment per region)
is kept as location 1. A second Bowtie2 pass with ``-k`` lists other places the
region fits. A location is reported as an alternative only when it is a
near-identical copy: its alignment score is at most ``max_score_gap`` below the
best one (default 12 = two mismatches at Bowtie2's default penalty of 6).

Output ``aligned_locations.bed`` (tab-separated, one row per region location):

    chrom  start  end  region_id  primary_mapq  strand
    location_index  location_count  is_primary  alignment_score

``primary_mapq`` is the MAPQ Bowtie2 gave the primary alignment (42 = unique
best hit, 0-1 = equally good alternatives). Alternative locations inherit it.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import OrderedDict

from .bedtools_closest import parse_bed_file
from .sam_to_bed import parse_cigar, parse_region_name

DEFAULT_MAX_SCORE_GAP = 12
HEADER = (
    "#chrom\tchromStart\tchromEnd\tname\tprimaryMapq\tstrand\t"
    "locationIndex\tlocationCount\tisPrimary\talignmentScore\n"
)


def _alignment_score(fields) -> int | None:
    for tag in fields[11:]:
        if tag.startswith("AS:i:"):
            try:
                return int(tag[5:])
            except ValueError:
                return None
    return None


def read_sam_locations(sam_path: str) -> "OrderedDict[str, list[dict]]":
    """Return {region_id: [alignment dicts]} from a Bowtie2 SAM (any -k)."""
    out: "OrderedDict[str, list[dict]]" = OrderedDict()
    with open(sam_path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("@") or not line.strip():
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 11:
                continue
            qname, flag, rname, pos, cigar = f[0], int(f[1]), f[2], f[3], f[5]
            if rname == "*" or pos == "0":
                continue
            ref_len, _ = parse_cigar(cigar)
            start = int(pos) - 1
            region_id = parse_region_name(qname).get("region_id", qname)
            out.setdefault(region_id, []).append({
                "chrom": rname,
                "start": start,
                "end": start + ref_len,
                "strand": "-" if (flag & 0x10) else "+",
                "score": _alignment_score(f),
            })
    return out


def _same_site(a: dict, b: dict) -> bool:
    """Same chromosome and the two placements overlap by at least half the shorter one.

    Covers identical placements and near-identical ones that differ only in
    where Bowtie2 put a gap or a few bases.
    """
    if a["chrom"] != b["chrom"]:
        return False
    overlap = min(a["end"], b["end"]) - max(a["start"], b["start"])
    shorter = min(a["end"] - a["start"], b["end"] - b["start"])
    return shorter > 0 and overlap >= shorter / 2.0


def build_locations(primary_bed: str, multi_sam: str | None,
                    max_score_gap: int = DEFAULT_MAX_SCORE_GAP) -> list[dict]:
    """Combine the primary alignment with near-identical alternative locations."""
    primaries = parse_bed_file(primary_bed)
    if primaries is None:
        raise FileNotFoundError(f"Primary BED not found: {primary_bed}")
    multi = read_sam_locations(multi_sam) if multi_sam and os.path.isfile(multi_sam) else {}

    rows: list[dict] = []
    for prim in primaries:
        rid = prim["name"]
        key = (prim["chrom"], prim["start"], prim["end"], prim["strand"])
        locs = [{
            "chrom": prim["chrom"], "start": prim["start"], "end": prim["end"],
            "strand": prim["strand"], "score": None, "primary": True,
        }]
        alts = multi.get(rid, [])
        scored = [a["score"] for a in alts if a["score"] is not None]
        best = max(scored) if scored else None
        for a in alts:
            if _same_site(a, locs[0]):
                if locs[0]["score"] is None:
                    locs[0]["score"] = a["score"]
                continue
            if any(_same_site(a, other) for other in locs[1:]):
                continue
            if best is not None and a["score"] is not None and a["score"] < best - max_score_gap:
                continue
            locs.append({**a, "primary": False})
        total = len(locs)
        for idx, loc in enumerate(locs, 1):
            rows.append({
                "chrom": loc["chrom"], "start": loc["start"], "end": loc["end"],
                "name": rid, "strand": loc["strand"], "mapq": prim["score"],
                "location_index": idx, "location_count": total,
                "is_primary": "Yes" if loc["primary"] else "No",
                "alignment_score": "" if loc["score"] is None else loc["score"],
            })
    return rows


def write_locations_bed(rows: list[dict], out_bed: str) -> None:
    os.makedirs(os.path.dirname(out_bed) or ".", exist_ok=True)
    with open(out_bed, "w", encoding="utf-8") as handle:
        handle.write(HEADER)
        for r in rows:
            handle.write(
                f"{r['chrom']}\t{r['start']}\t{r['end']}\t{r['name']}\t{r['mapq']}\t{r['strand']}\t"
                f"{r['location_index']}\t{r['location_count']}\t{r['is_primary']}\t{r['alignment_score']}\n"
            )


def read_locations_bed(path: str) -> list[dict]:
    """Read aligned_locations.bed into query dicts usable by strand_neighbors."""
    rows = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 10:
                continue
            rows.append({
                "chrom": f[0], "start": int(f[1]), "end": int(f[2]), "name": f[3],
                "score": f[4], "strand": f[5], "location_index": int(f[6]),
                "location_count": int(f[7]), "is_primary": f[8], "alignment_score": f[9],
            })
    return rows


def run(primary_bed, multi_sam, output_bed, max_score_gap=DEFAULT_MAX_SCORE_GAP) -> int:
    """Pipeline entry point. Returns the number of regions with more than one location."""
    rows = build_locations(primary_bed, multi_sam, max_score_gap)
    write_locations_bed(rows, output_bed)
    regions = {r["name"] for r in rows}
    multi = {r["name"] for r in rows if r["location_count"] > 1}
    print(
        f"Written {output_bed}; regions: {len(regions)}, with >1 location: {len(multi)}, "
        f"location rows: {len(rows)}"
    )
    return len(multi)


def main() -> int:
    ap = argparse.ArgumentParser(description="Alternative genome locations per region")
    ap.add_argument("--primary-bed", required=True, help="aligned.bed")
    ap.add_argument("--multi-sam", required=True, help="Bowtie2 -k SAM")
    ap.add_argument("--output", required=True, help="aligned_locations.bed")
    ap.add_argument("--max-score-gap", type=int, default=DEFAULT_MAX_SCORE_GAP)
    args = ap.parse_args()
    run(args.primary_bed, args.multi_sam, args.output, args.max_score_gap)
    return 0


if __name__ == "__main__":
    sys.exit(main())
