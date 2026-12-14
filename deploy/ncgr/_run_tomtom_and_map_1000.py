import os

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
RUN = "YPETHANOL_meme_n1000_evt005"
OUT = f"{REMOTE}/data/output/{RUN}"
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
JASPAR = "/home/jm/meme/motif_databases/JASPAR/JASPAR2020_CORE_fungi_redundant.meme"


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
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
    cmd = (
        f"cd {REMOTE} && "
        "export PATH=/home/jm/meme/bin:/home/jm/sw/miniconda3/envs/memesuite/bin:/home/jm/sw/miniconda3/bin:/usr/bin:/bin && "
        f"/home/jm/meme/bin/tomtom -oc {OUT}/tomtom_output {OUT}/meme_output/meme.xml {JASPAR} && "
        f"{PY} run_pipeline.py "
        "--run-mode skip_motifs "
        f"--name {RUN} "
        f"--output-dir {REMOTE}/data/output "
        f"--regions-fasta {REMOTE}/data/input/regions/YPETHANOL_top200_FR.fa "
        f"--reference-fasta {REMOTE}/data/references/Yeast/reference.fasta "
        f"--gff {REMOTE}/data/references/Yeast/annotations.gff "
        f"--meme-txt {OUT}/meme_output/meme.txt "
        f"--tomtom-tsv {OUT}/tomtom_output/tomtom.tsv "
        f"--jaspar-db {JASPAR} && "
        f"echo '--- done ---' && "
        f"ls -lh {OUT}/tomtom_output/tomtom.tsv {OUT}/nearest_genes.bed {OUT}/TF_Closest_Genes_Report.csv"
    )
    _, o, e = c.exec_command(cmd, timeout=2400)
    print(o.read().decode())
    err = e.read().decode()
    if err.strip():
        print(err)
    c.close()


if __name__ == "__main__":
    main()
