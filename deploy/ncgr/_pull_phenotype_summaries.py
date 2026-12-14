"""Pull completed *_meme_n1000_evt005 run_summary (+ FIMO counts) from NCGR."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
OUT_DIR = Path(r"C:\Users\sriha\Downloads")
ROOT = Path(r"C:\Users\sriha\OneDrive\Documents\DIS_SPRING")


def load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    load_dotenv()
    pwd = os.environ.get("NCGR_SSH_PASSWORD") or os.environ["NCGR_SSH_PASSWORD"]
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        "skylight.ncgr.org",
        42935,
        "tvemuri",
        password=pwd,
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )
    py = f"""
import json, os, glob, csv
from pathlib import Path
root = Path("{REMOTE}/data/output")
rows = []
for p in sorted(root.glob("*_meme_n1000_evt005/run_summary.json")):
    s = json.loads(p.read_text())
    run = p.parent.name
    pheno = run.replace("_meme_n1000_evt005", "")
    # FIMO q001
    fimo_tsv = p.parent / "fimo_output" / "fimo.tsv"
    if not fimo_tsv.exists():
        # try alternate
        cands = list(p.parent.glob("**/fimo.tsv"))
        fimo_tsv = cands[0] if cands else None
    fimo_hits = fimo_motifs = ""
    if fimo_tsv and fimo_tsv.is_file():
        motifs=set(); hits=0
        with fimo_tsv.open() as f:
            for line in f:
                if not line.strip() or line.startswith("#") or line.startswith("motif_id"):
                    continue
                hits += 1
                motifs.add(line.split("\\t")[0])
        fimo_hits = hits
        fimo_motifs = len(motifs)
    # P1e4 aggregated rows
    p1e4 = p.parent / "FIMO_P1e4_Closest_Genes_Report.csv"
    p1e4_rows = ""
    if p1e4.is_file():
        with p1e4.open() as f:
            p1e4_rows = max(0, sum(1 for _ in f) - 1)
    rows.append({{
        "phenotype": pheno,
        "aligned": s.get("aligned_regions", ""),
        "overlap": s.get("regions_with_overlap", ""),
        "motifs": s.get("motifs_discovered", ""),
        "tf_matches": s.get("tf_matches", ""),
        "fimo_q001_hits": fimo_hits,
        "fimo_q001_motifs": fimo_motifs,
        "fimo_p1e4_tf_gene_rows": p1e4_rows,
        "top_gene": (s.get("top_genes") or [""])[0],
        "alignment_pct": s.get("alignment_pct", ""),
        "gene_overlap_pct": s.get("gene_overlap_pct", ""),
    }})
print(json.dumps(rows, indent=2))
print("COUNT", len(rows), file=__import__("sys").stderr)
"""
    cmd = f"/home/jm/sw/miniconda3/envs/memesuite/bin/python3 - <<'PY'\n{py}\nPY"
    _, o, e = c.exec_command(cmd, timeout=180)
    out = o.read().decode()
    err = e.read().decode()
    c.close()
    if err.strip():
        print(err, flush=True)
    # parse JSON (ignore trailing non-json)
    start = out.find("[")
    end = out.rfind("]") + 1
    rows = json.loads(out[start:end])
    csv_path = OUT_DIR / "phenotype_summary_n1000_evt005_partial.csv"
    fields = list(rows[0].keys()) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {csv_path} n={len(rows)}")
    for r in rows:
        print(
            f"{r['phenotype']:28} aln={r['aligned']:3} ov={r['overlap']:3} "
            f"motifs={r['motifs']:3} tf={r['tf_matches']:3} "
            f"fimoQ={r['fimo_q001_hits']}/{r['fimo_q001_motifs']} p1e4={r['fimo_p1e4_tf_gene_rows']}"
        )


if __name__ == "__main__":
    main()
