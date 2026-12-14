"""Emit appendix LaTeX table rows from partial phenotype CSV."""
import csv
from pathlib import Path

csv_path = Path(r"C:\Users\sriha\Downloads\phenotype_summary_n1000_evt005_partial.csv")
rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
# sort by phenotype name
rows.sort(key=lambda r: r["phenotype"])

lines = []
for r in rows:
    ph = r["phenotype"].replace("_", r"\_")
    aln = r["aligned"]
    ov = r["overlap"]
    mot = r["motifs"]
    tf = r["tf_matches"]
    fq = r["fimo_q001_hits"] if r["fimo_q001_hits"] != "" else "--"
    fm = r["fimo_q001_motifs"] if r["fimo_q001_motifs"] != "" else "--"
    lines.append(f"{ph} & {aln} & {ov} & {mot} & {tf} & {fq} & {fm} \\\\")

out = Path(r"C:\Users\sriha\Downloads\appendix_phenotype_rows.tex")
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"n={len(rows)} wrote {out}")
