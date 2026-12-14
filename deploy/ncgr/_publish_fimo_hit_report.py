import os

import paramiko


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
    s = c.open_sftp()
    s.put(
        r"c:/Users/sriha/OneDrive/Documents/DIS_SPRING/motif2gene/fimo_known_motifs.py",
        "/home/tvemuri/Motif2Gene/motif2gene/fimo_known_motifs.py",
    )
    s.close()
    cmd = (
        "cd /home/tvemuri/Motif2Gene && "
        "/home/jm/sw/miniconda3/envs/memesuite/bin/python3 -c "
        "\"from motif2gene.fimo_known_motifs import _build_hit_level_csv; "
        "run='/home/tvemuri/Motif2Gene/data/output/YPETHANOL_fimo_known_demo'; "
        "n=_build_hit_level_csv(run+'/fimo_hits.bed', run+'/fimo_nearest_genes.bed', "
        "run+'/FIMO_Hit_Level_Report.csv'); print(n)\" && "
        "head -5 /home/tvemuri/Motif2Gene/data/output/YPETHANOL_fimo_known_demo/FIMO_Hit_Level_Report.csv"
    )
    _, o, e = c.exec_command(cmd, timeout=120)
    print(o.read().decode())
    print(e.read().decode())
    c.close()


if __name__ == "__main__":
    main()
