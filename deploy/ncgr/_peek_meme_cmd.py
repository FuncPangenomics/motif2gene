"""Print MEME command / settings from NCGR model run XML."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[2]


def load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    load_dotenv()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        "skylight.ncgr.org",
        42935,
        "tvemuri",
        password=os.environ["NCGR_SSH_PASSWORD"],
        timeout=90,
        banner_timeout=90,
        auth_timeout=90,
        allow_agent=False,
        look_for_keys=False,
    )
    remote = """
python3 <<'PY'
import re, os
for name in [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
    "YPACETATE_top200_FR_nmotifs15",
]:
    xml = f"/home/tvemuri/Motif2Gene/data/output/{name}/meme_output/meme.xml"
    txt = f"/home/tvemuri/Motif2Gene/data/output/{name}/meme_output/meme.txt"
    print("====", name)
    if os.path.isfile(xml):
        text = open(xml, errors="ignore").read(50000)
        for key in ("command_line", "nmotifs", "evt", "max_motifs", "evalue_threshold", "evt_threshold"):
            for m in re.finditer(rf"{key}[^\\n<]{{0,200}}", text, re.I):
                print(m.group(0)[:220])
                break
        for m in re.finditer(r'(nmotifs|evt|maxsites)="([^"]+)"', text):
            print(m.group(0))
    if os.path.isfile(txt):
        for i, line in enumerate(open(txt, errors="ignore")):
            if i > 80:
                break
            if any(k in line.lower() for k in ("command", "nmotifs", "evt", "e-value threshold", "stopping")):
                print("TXT:", line.strip()[:220])
PY
"""
    _, stdout, stderr = client.exec_command(remote, timeout=90)
    stdout.channel.recv_exit_status()
    print(stdout.read().decode())
    err = stderr.read().decode().strip()
    if err:
        print(err)
    client.close()


if __name__ == "__main__":
    main()
