import os
from pathlib import Path

import paramiko


REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(r"c:/Users/sriha/OneDrive/Documents/DIS_SPRING")
FILES = [
    "motif2gene/pipeline_config.py",
    "motif2gene/meme_runner.py",
    "motif2gene/pipeline_core.py",
    "motif2gene/fimo_known_motifs.py",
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
    for rel in FILES:
        s.put(str(ROOT / rel), f"{REMOTE}/{rel}")
        print("uploaded", rel)
    s.close()
    _, o, _ = c.exec_command(
        f"cd {REMOTE} && ls -l motif2gene/fimo_known_motifs.py motif2gene/pipeline_core.py",
        timeout=30,
    )
    print(o.read().decode())
    c.close()


if __name__ == "__main__":
    main()
