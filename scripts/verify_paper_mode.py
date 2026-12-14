#!/usr/bin/env python3
"""Check that paper-compatible mode still reproduces the published reports.

Runs the report builders from a REFERENCE git revision (default: tag
``bibm26-paper``) and the CURRENT code in paper mode on the same finished run
folder, then compares the outputs byte for byte:

  integrated_report.txt, tf_gene_mapping.txt, TF_Closest_Genes_Report.csv
  (+ the two FIMO reports when --with-fimo-fixture is given, using a tiny
   synthetic hit set, because FIMO outputs normally live on NCGR)

Usage:
  python scripts/verify_paper_mode.py [RUN_DIR] [--ref bibm26-paper] [--with-fimo-fixture]

RUN_DIR needs aligned.bed, reference.bed, nearest_genes.bed, meme_output/meme.txt,
tomtom_output/tomtom.tsv (default: pipeline_output/YPETHANOL_top200_FR).
Exit code 0 = identical, 1 = difference. See CHANGELOG.md.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FIMO_HITS = [
    "#chrom\tchromStart\tchromEnd\tname\tscore\tstrand\tregion\tmotif_id\tmotif_alt_id\tfimo_start\tfimo_stop\tpvalue\tqvalue",
    "chrXII\t954660\t954670\tFR1|MA0001|11-21\t0\t+\tFR1\tMA0001.1\tRLM1\t11\t21\t1e-6\t0.002",
    "chrXII\t954700\t954712\tFR1|MA0001|51-63\t0\t-\tFR1\tMA0001.1\tRLM1\t51\t63\t2e-6\t0.004",
    "chrII\t697950\t697960\tFR4|MA0002|31-41\t0\t-\tFR4\tMA0002.1\tROX1\t31\t41\t1e-6\t0.003",
]
FIMO_NEAR = [
    "chrXII\t954660\t954670\tFR1|MA0001|11-21\t0\t+\tchrXII\t954490\t954889\tYLR416C\t0\t-\t0\tYes",
    "chrXII\t954700\t954712\tFR1|MA0001|51-63\t0\t-\tchrXII\t954490\t954889\tYLR416C\t0\t-\t0\tYes",
    "chrII\t697950\t697960\tFR4|MA0002|31-41\t0\t-\tchrII\t698353\t699943\tYBR239C\t0\t-\t393\tNo",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", nargs="?", type=Path, default=ROOT / "pipeline_output" / "YPETHANOL_top200_FR")
    ap.add_argument("--ref", default="bibm26-paper", help="git revision with the published code")
    ap.add_argument("--with-fimo-fixture", action="store_true")
    args = ap.parse_args()

    run = args.run_dir
    for need in ("aligned.bed", "reference.bed", "nearest_genes.bed",
                 "meme_output/meme.txt", "tomtom_output/tomtom.tsv"):
        if not (run / need).is_file():
            print(f"missing {run / need}")
            return 2

    tmp = Path(tempfile.mkdtemp(prefix="m2g_verify_"))
    try:
        data = subprocess.run(["git", "archive", args.ref, "motif2gene"], cwd=ROOT,
                              capture_output=True, check=True).stdout
        ref_code = tmp / "ref_code"
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            try:
                tar.extractall(ref_code, filter="data")
            except TypeError:  # Python < 3.12 has no extraction filters
                tar.extractall(ref_code)
        rev = subprocess.run(["git", "rev-parse", "--short", f"{args.ref}^{{commit}}"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip()
        print(f"reference: {args.ref} ({rev})")

        a, b = tmp / "reference_output", tmp / "paper_mode_output"
        for d in (a, b):
            d.mkdir()
            for f in ("aligned.bed", "reference.bed", "nearest_genes.bed"):
                shutil.copy(run / f, d / f)
            shutil.copytree(run / "meme_output", d / "meme_output")
            shutil.copytree(run / "tomtom_output", d / "tomtom_output")
            if args.with_fimo_fixture:
                (d / "fimo_hits.bed").write_text("\n".join(FIMO_HITS) + "\n")
                (d / "fimo_nearest_genes.bed").write_text("\n".join(FIMO_NEAR) + "\n")
        if args.with_fimo_fixture:
            (b / "FIMO_Q001_Hit_Level_Report.csv").write_text("placeholder\n")

        fimo_old = ""
        if args.with_fimo_fixture:
            fimo_old = (
                "from motif2gene import fimo_known_motifs as fk\n"
                "fk._build_final_csv(A+'/fimo_hits.bed', A+'/fimo_nearest_genes.bed', A+'/FIMO_Q001_Closest_Genes_Report.csv')\n"
                "fk._build_hit_level_csv(A+'/fimo_hits.bed', A+'/fimo_nearest_genes.bed', A+'/FIMO_Q001_Hit_Level_Report.csv')\n"
            )
        old_script = (
            f"import sys\nsys.path.insert(0, r'{ref_code}')\n"
            "from motif2gene import interpret_meme_tomtom_genes as i, map_tomtom_tfs_to_genes as m, "
            "build_tf_closest_genes_report as b\n"
            f"A = r'{a}'\n"
            "i.run(A+'/meme_output/meme.txt', A+'/tomtom_output/tomtom.tsv', A+'/nearest_genes.bed', "
            "A+'/integrated_report.txt', 'VERIFY')\n"
            "m.run(A+'/tomtom_output/tomtom.tsv', A+'/meme_output/meme.txt', A+'/integrated_report.txt', "
            "A+'/tf_gene_mapping.txt', genes_bed=A+'/nearest_genes.bed')\n"
            "b.run(A+'/tf_gene_mapping.txt', A+'/TF_Closest_Genes_Report.csv')\n" + fimo_old
        )
        r = subprocess.run([sys.executable, "-c", old_script], capture_output=True, text=True)
        if r.returncode:
            print("reference run failed:\n", r.stderr[-800:])
            return 2
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "add_strand_neighbors_to_run.py"),
                            str(b), "--name", "VERIFY", "--paper-mode"],
                           capture_output=True, text=True, cwd=ROOT)
        if r.returncode:
            print("paper-mode run failed:\n", r.stderr[-800:])
            return 2

        files = ["integrated_report.txt", "tf_gene_mapping.txt", "TF_Closest_Genes_Report.csv"]
        if args.with_fimo_fixture:
            files += ["FIMO_Q001_Closest_Genes_Report.csv", "FIMO_Q001_Hit_Level_Report.csv"]
        ok = True
        for f in files:
            same = sha(a / f) == sha(b / f)
            ok &= same
            print(f"{'SAME' if same else 'DIFF'}  {f}  reference={sha(a / f)}  paper-mode={sha(b / f)}")
        print("PAPER MODE REPRODUCES THE REFERENCE" if ok else "MISMATCH: paper mode differs from the reference")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
