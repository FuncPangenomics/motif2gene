"""Download inputs needed for literature reports (not the old LLM outputs)."""
import os
from pathlib import Path

import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE_BASE = "/home/tvemuri/Motif2Gene/data/output"
RUNS = ["YPETHANOL_meme_n1000_evt005", "YPACETATE_meme_n1000_evt005"]
FILES = [
    "run_summary.json",
    "TF_Closest_Genes_Report.csv",
    "FIMO_Q001_Closest_Genes_Report.csv",
    "FIMO_P1e4_Closest_Genes_Report.csv",
    "FIMO_P1e4_Hit_Level_Report.csv",
]


def main():
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    out = Path.home() / "Downloads" / "Motif2Gene_literature_inputs"
    out.mkdir(parents=True, exist_ok=True)
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, PORT, USER, password=pwd, timeout=60, allow_agent=False, look_for_keys=False)
    sftp = c.open_sftp()
    n = 0
    for run in RUNS:
        d = out / run
        d.mkdir(parents=True, exist_ok=True)
        for fn in FILES:
            remote = f"{REMOTE_BASE}/{run}/{fn}"
            local = d / fn
            try:
                sftp.get(remote, str(local))
                print("ok", local)
                n += 1
            except OSError:
                print("skip", remote)
    sftp.close()
    c.close()
    print(f"\n{n} files -> {out}")


if __name__ == "__main__":
    main()
