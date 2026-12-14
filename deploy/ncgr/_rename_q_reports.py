import os

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
RUNS = [
    "YPETHANOL_fimo_known_demo",
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
]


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
        f"{REMOTE}/motif2gene/fimo_known_motifs.py",
    )
    s.close()

    for run in RUNS:
        run_dir = f"{REMOTE}/data/output/{run}"
        cmd = (
            f"cd {run_dir} && "
            "test -f FIMO_Closest_Genes_Report.csv && cp -f FIMO_Closest_Genes_Report.csv FIMO_Q001_Closest_Genes_Report.csv || true; "
            "test -f FIMO_Hit_Level_Report.csv && cp -f FIMO_Hit_Level_Report.csv FIMO_Q001_Hit_Level_Report.csv || true; "
            "ls -lh FIMO*_Report.csv 2>/dev/null || true"
        )
        _, o, e = c.exec_command(cmd, timeout=60)
        print(f"=== {run} ===")
        print(o.read().decode())
        err = e.read().decode()
        if err.strip():
            print(err)

    c.close()


if __name__ == "__main__":
    main()
