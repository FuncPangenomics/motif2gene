#!/usr/bin/env python3
"""Motif-instance level report: one row per motif occurrence (MEME site or FIMO hit)
at every genome location of its region, with the strand-aware gene neighbors of
the INSTANCE itself.

For every instance the columns give
  * which motif (MEME motif + TOMTOM TF matches, or JASPAR motif from FIMO)
  * where it sits in the region (1-based, inclusive), p-value (q-value for FIMO), site sequence
  * where it sits on the genome (chromosome, BED and 1-based start, end) and its genome strand
  * the closest gene in four slots (same/opposite strand x upstream/downstream),
    each with coordinates, signed distance, overlap flag and rank - measured from the
    instance, in the instance's own orientation.

The region-level reports (Region_Strand_Neighbors_Report.csv and the FIMO hit-level
report) describe the whole ~100 bp region; this report is the instance-level view.
It is an additional file; no existing report changes.

MEME sites are read from "sites sorted by position p-value" in meme.txt. MEME ran on the
given strand only (no -revcomp), so a site has the orientation of its region unless
meme.txt carries a Strand column.
"""
import argparse
import csv
import os
import re
from collections import defaultdict

from .strand_neighbors import SLOTS, SLOT_FIELDS, SUMMARY_FIELDS, load_by_region, neighbors_for_region

INSTANCE_FIELDS = (
    "Source", "Motif_ID", "Motif_Name", "TOMTOM_TF_Matches", "Region_ID",
    "Location_Index", "Location_Count", "Is_Primary",
    "Site_Local_Start", "Site_Local_End", "Site_Sequence", "Pvalue", "Qvalue",
    "Instance_Chrom", "Instance_Chrom_Name", "Instance_Start", "Instance_Start_1based",
    "Instance_End", "Instance_Strand", "Motif_Strand_in_Region",
)


def header() -> list[str]:
    cols = list(INSTANCE_FIELDS)
    for prefix, _, _ in SLOTS:
        cols.extend(f"{prefix}_{f}" for f in SLOT_FIELDS)
    cols.extend(SUMMARY_FIELDS)
    return cols


# ---------------------------------------------------------------------------
# MEME site parser
# ---------------------------------------------------------------------------

def parse_meme_sites(meme_file: str) -> list[dict]:
    """Return one dict per MEME site (motif, region, local position, p-value, sequence)."""
    from .interpret_meme_tomtom_genes import parse_meme_txt
    motifs, _ = parse_meme_txt(meme_file)
    if not motifs:
        return []
    with open(meme_file, "r", encoding="utf-8", errors="replace") as handle:
        lines = handle.read().splitlines()

    sites = []
    i = 0
    pat = re.compile(r"Motif\s+(\S+)\s+(MEME-\d+)\s+sites sorted by position p-value")
    while i < len(lines):
        m = pat.search(lines[i])
        if not m:
            i += 1
            continue
        motif = motifs.get(m.group(2), {})
        width = motif.get("width") or len(m.group(1))
        consensus = motif.get("consensus", m.group(1))
        # find "Sequence name" header then the underline that gives the Site column
        j = i + 1
        while j < len(lines) and not lines[j].lstrip().startswith("Sequence name"):
            j += 1
        has_strand = j < len(lines) and "Strand" in lines[j]
        site_col = None
        if j + 1 < len(lines):
            groups = [g for g in re.finditer(r"-+", lines[j + 1])]
            if groups:
                site_col = groups[-1].start()
        k = j + 2
        while k < len(lines):
            row = lines[k]
            if not row.strip() or row.startswith("---"):
                break
            tok = row.split()
            idx = 1
            strand = "+"
            if has_strand and len(tok) > 1 and tok[1] in {"+", "-"}:
                strand = tok[1]
                idx = 2
            try:
                start = int(tok[idx])
                pvalue = float(tok[idx + 1])
            except (IndexError, ValueError):
                k += 1
                continue
            seq = ""
            if site_col is not None:
                seq = row[site_col:site_col + width].strip()
            sites.append({
                "motif_id": m.group(2), "consensus": consensus, "width": width,
                "region": tok[0], "start": start, "end": start + width - 1,
                "pvalue": pvalue, "strand": strand, "sequence": seq,
            })
            k += 1
        i = k
    return sites


# ---------------------------------------------------------------------------
# Row building
# ---------------------------------------------------------------------------

def _tf_matches(consensus, motif_to_tfs) -> str:
    seen = []
    for tf in sorted(motif_to_tfs.get(consensus, []), key=lambda x: x["q_value"]):
        if tf["target_id"] not in seen:
            seen.append(tf["target_id"])
    return ", ".join(seen)


def _instance_row(base: dict, loc: dict, local_start: int, local_end: int,
                  motif_strand: str, genes_by_chrom: dict, chrom_mapping: dict) -> dict:
    from .fimo_known_motifs import _combine_strands, _project_to_genome
    region = {
        "strand": loc["Region_Strand"],
        "start": int(loc["Region_Start"]),
        "end": int(loc["Region_End"]),
    }
    g_start, g_end = _project_to_genome(region, local_start, local_end)
    # Gapped alignments (insertions/deletions) make the linear projection a few bp
    # off; keep the instance inside the aligned region.
    g_start = max(region["start"], min(g_start, region["end"] - 1))
    g_end = min(region["end"], max(g_end, g_start + 1))
    genome_strand = _combine_strands(region["strand"], motif_strand)
    chrom = loc["Region_Chrom"]
    chrom_name = chrom_mapping.get(chrom, chrom)
    query = {"name": base["Region_ID"], "chrom": chrom, "start": g_start, "end": g_end,
             "strand": genome_strand}
    nb = neighbors_for_region(query, genes_by_chrom.get(chrom_name, []), chrom_name=chrom_name)
    row = dict(base)
    row.update({
        "Location_Index": loc.get("Location_Index", 1),
        "Location_Count": loc.get("Location_Count", 1),
        "Is_Primary": loc.get("Is_Primary", "Yes"),
        "Site_Local_Start": local_start, "Site_Local_End": local_end,
        "Instance_Chrom": chrom, "Instance_Chrom_Name": chrom_name,
        "Instance_Start": g_start, "Instance_Start_1based": g_start + 1,
        "Instance_End": g_end, "Instance_Strand": genome_strand,
        "Motif_Strand_in_Region": motif_strand,
    })
    for prefix, _, _ in SLOTS:
        for f in SLOT_FIELDS:
            row[f"{prefix}_{f}"] = nb[f"{prefix}_{f}"]
    for f in SUMMARY_FIELDS:
        row[f] = nb[f]
    return row


def _read_fimo_hits(fimo_hits_bed: str) -> list[dict]:
    hits = []
    if not fimo_hits_bed or not os.path.isfile(fimo_hits_bed):
        return hits
    with open(fimo_hits_bed, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            f = line.rstrip("\n").split("\t")
            if len(f) < 13:
                continue
            hits.append({
                "region": f[6], "genome_strand": f[5], "motif_id": f[7], "motif_alt_id": f[8],
                "local_start": int(f[9]), "local_end": int(f[10]),
                "pvalue": float(f[11]), "qvalue": float(f[12]),
            })
    return hits


def build_rows(meme_txt, tomtom_tsv, fimo_hits_bed, strand_csv, reference_bed,
               chrom_mapping=None) -> list[dict]:
    from .fimo_known_motifs import _combine_strands, _genes_by_chrom
    from .interpret_meme_tomtom_genes import parse_tomtom_tsv
    chrom_mapping = chrom_mapping or {}
    strand_rows = load_by_region(strand_csv)
    if not strand_rows or not reference_bed or not os.path.isfile(reference_bed):
        return []
    genes_by_chrom = _genes_by_chrom(reference_bed, chrom_mapping)
    motif_to_tfs = parse_tomtom_tsv(tomtom_tsv) if tomtom_tsv else defaultdict(list)

    rows = []
    # --- MEME sites -------------------------------------------------------
    for s in (parse_meme_sites(meme_txt) if meme_txt and os.path.isfile(meme_txt) else []):
        locs = strand_rows.get(s["region"])
        if not locs:
            continue
        base = {
            "Source": "MEME", "Motif_ID": s["consensus"], "Motif_Name": s["motif_id"],
            "TOMTOM_TF_Matches": _tf_matches(s["consensus"], motif_to_tfs),
            "Region_ID": s["region"], "Site_Sequence": s["sequence"],
            "Pvalue": s["pvalue"], "Qvalue": "",
        }
        for loc in locs:
            rows.append(_instance_row(base, loc, s["start"], s["end"], s["strand"],
                                      genes_by_chrom, chrom_mapping))
    # --- FIMO hits --------------------------------------------------------
    for h in _read_fimo_hits(fimo_hits_bed):
        locs = strand_rows.get(h["region"])
        if not locs:
            continue
        primary_strand = locs[0].get("Region_Strand", "+")
        motif_strand = _combine_strands(primary_strand, h["genome_strand"])
        if motif_strand not in {"+", "-"}:
            motif_strand = "+"
        base = {
            "Source": "FIMO", "Motif_ID": h["motif_id"], "Motif_Name": h["motif_alt_id"],
            "TOMTOM_TF_Matches": "", "Region_ID": h["region"], "Site_Sequence": "",
            "Pvalue": h["pvalue"], "Qvalue": h["qvalue"],
        }
        for loc in locs:
            rows.append(_instance_row(base, loc, h["local_start"], h["local_end"], motif_strand,
                                      genes_by_chrom, chrom_mapping))

    def _num(x):
        m = re.search(r"\d+", x)
        return int(m.group()) if m else 0

    rows.sort(key=lambda r: (r["Source"], r["Motif_Name"], float(r["Pvalue"]),
                             _num(r["Region_ID"]), int(r["Location_Index"])))
    return rows


def run(meme_txt, tomtom_tsv, fimo_hits_bed, strand_csv, reference_bed, csv_out,
        chrom_mapping=None) -> int:
    """Pipeline entry point. Writes ``csv_out``; returns the number of rows."""
    rows = build_rows(meme_txt, tomtom_tsv, fimo_hits_bed, strand_csv, reference_bed, chrom_mapping)
    if not rows:
        print("[motif-instances] nothing to write (needs strand_neighbors.csv, reference BED and "
              "MEME sites or FIMO hits).")
        return 0
    os.makedirs(os.path.dirname(csv_out) or ".", exist_ok=True)
    with open(csv_out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header())
        writer.writeheader()
        writer.writerows(rows)
    n_meme = sum(1 for r in rows if r["Source"] == "MEME")
    print(f"Motif-instance report written: {csv_out} "
          f"({n_meme} MEME + {len(rows) - n_meme} FIMO instance rows)")
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description="Motif-instance level strand-aware gene neighbors")
    ap.add_argument("--meme-txt")
    ap.add_argument("--tomtom-tsv")
    ap.add_argument("--fimo-hits-bed")
    ap.add_argument("--strand-csv", required=True)
    ap.add_argument("--reference-bed", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    from .reference_store import YEAST_CHROM_MAPPING
    run(args.meme_txt, args.tomtom_tsv, args.fimo_hits_bed, args.strand_csv,
        args.reference_bed, args.output, YEAST_CHROM_MAPPING)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
