import os

import paramiko


HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
JASPAR = "/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme"
PTHRESH = "1e-4"

RUNS = [
    ("YPETHANOL_meme_n1000_evt005", "YPETHANOL_top200_FR.fa"),
    ("YPACETATE_meme_n1000_evt005", "YPACETATE_top200_FR.fa"),
]


def run_remote(c, cmd, timeout=1800):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode()
    err = e.read().decode()
    code = o.channel.recv_exit_status()
    return code, out, err


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        HOST,
        PORT,
        USER,
        password=pwd,
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )

    for run_name, fasta_name in RUNS:
        run_dir = f"{REMOTE}/data/output/{run_name}"
        fimo_dir = f"{run_dir}/fimo_p1e4_output"
        hits_bed = f"{run_dir}/fimo_p1e4_hits.bed"
        nearest_bed = f"{run_dir}/fimo_p1e4_nearest_genes.bed"
        agg_csv = f"{run_dir}/FIMO_P1e4_Closest_Genes_Report.csv"
        hit_csv = f"{run_dir}/FIMO_P1e4_Hit_Level_Report.csv"
        fasta = f"{REMOTE}/data/input/regions/{fasta_name}"
        aligned_bed = f"{run_dir}/aligned.bed"
        ref_bed = f"{run_dir}/reference.bed"
        fimo_tsv = f"{fimo_dir}/fimo.tsv"

        print(f"=== {run_name} ===")

        fimo_cmd = (
            f"export PATH=/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/usr/bin:/bin && "
            f"/home/jm/meme/bin/fimo --oc {fimo_dir} --thresh {PTHRESH} {JASPAR} {fasta}"
        )
        code, out, err = run_remote(c, fimo_cmd, timeout=1800)
        if out.strip():
            print(out)
        if err.strip():
            print(err)
        if code != 0:
            raise RuntimeError(f"FIMO failed for {run_name} (exit {code})")

        py_cmd = f"""cd {REMOTE} && /home/jm/sw/miniconda3/envs/memesuite/bin/python3 - <<'PY'
from motif2gene.fimo_known_motifs import (
    _load_aligned_regions, _read_fimo_rows, _write_fimo_hits_bed,
    _build_final_csv, _build_hit_level_csv
)
from motif2gene.bedtools_closest import run as bedtools_run
import json

aligned_bed = "{aligned_bed}"
fimo_tsv = "{fimo_tsv}"
hits_bed = "{hits_bed}"
ref_bed = "{ref_bed}"
nearest_bed = "{nearest_bed}"
agg_csv = "{agg_csv}"
hit_csv = "{hit_csv}"

chrom_mapping = {{}}
meta_path = "{REMOTE}/data/references/Yeast/meta.json"
with open(meta_path, "r", encoding="utf-8") as f:
    meta = json.load(f)
chrom_mapping.update(meta.get("chrom_mapping", {{}}))

aligned = _load_aligned_regions(aligned_bed, chrom_mapping)
rows = _read_fimo_rows(fimo_tsv)
kept = _write_fimo_hits_bed(rows, aligned, hits_bed)
bedtools_run(query_bed=hits_bed, reference_bed=ref_bed, output_file=nearest_bed, chrom_mapping=chrom_mapping)
agg_n = _build_final_csv(hits_bed, nearest_bed, agg_csv)
hit_n = _build_hit_level_csv(hits_bed, nearest_bed, hit_csv)
print(f"kept_hits={{kept}}")
print(f"agg_rows={{agg_n}}")
print(f"hit_rows={{hit_n}}")
PY"""
        code, out, err = run_remote(c, py_cmd, timeout=1800)
        print(out)
        if err.strip():
            print(err)
        if code != 0:
            raise RuntimeError(f"Post-processing failed for {run_name} (exit {code})")

        check_cmd = (
            f"ls -lh {agg_csv} {hit_csv} && "
            f"head -2 {agg_csv} && "
            f"wc -l {hit_csv}"
        )
        code, out, err = run_remote(c, check_cmd, timeout=60)
        print(out)
        if err.strip():
            print(err)
        if code != 0:
            raise RuntimeError(f"Verification failed for {run_name} (exit {code})")

    c.close()


if __name__ == "__main__":
    main()
