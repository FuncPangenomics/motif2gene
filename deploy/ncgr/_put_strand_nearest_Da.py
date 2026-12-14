"""Run strand-aware top-2 nearest-gene reports on NCGR and leave the CSVs there."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "strand_nearest_Da.py"
OUT = f"{REMOTE}/data/output/strand_nearest_Da"
PY = "/home/jm/sw/miniconda3/envs/memesuite/bin/python3"
CANDIDATES = {
    "YPETHANOL": [
        f"{REMOTE}/data/output/YPETHANOL_meme_n1000_evt005",
        f"{REMOTE}/data/output/YPETHANOL_top200_FR_nmotifs15",
        f"{REMOTE}/data/output/YPETHANOL_top200_FR",
    ],
    "YPACETATE": [
        f"{REMOTE}/data/output/YPACETATE_meme_n1000_evt005",
        f"{REMOTE}/data/output/YPACETATE_top200_FR_nmotifs15",
        f"{REMOTE}/data/output/YPACETATE_top200_FR",
    ],
}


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
        HOST,
        PORT,
        USER,
        password=os.environ["NCGR_SSH_PASSWORD"],
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )
    sftp = client.open_sftp()
    remote_script = f"{REMOTE}/scripts/strand_nearest_Da.py"
    client.exec_command(f"mkdir -p {REMOTE}/scripts {OUT}")[1].channel.recv_exit_status()
    sftp.put(str(SCRIPT), remote_script)

    runs = []
    for phenotype, dirs in CANDIDATES.items():
        chosen = None
        for directory in dirs:
            try:
                sftp.stat(f"{directory}/aligned.bed")
                sftp.stat(f"{directory}/reference.bed")
                chosen = directory
                break
            except OSError:
                continue
        if chosen is None:
            raise SystemExit(f"No aligned.bed + reference.bed found for {phenotype}")
        print(f"{phenotype}: {chosen}")
        runs.append(f"{phenotype}={chosen}")

    cmd = (
        f"cd {REMOTE} && {PY} {remote_script} --out-root {OUT} "
        + " ".join(f"--run {item}" for item in runs)
        + f" && rm -f {OUT}/YPETHANOL/top2_nearest_genes_Da.csv {OUT}/YPACETATE/top2_nearest_genes_Da.csv"
        + f" && echo '--- files ---' && find {OUT} -type f -printf '%p %s\\n'"
    )
    _, stdout, stderr = client.exec_command(cmd, timeout=180)
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err.strip():
        print(err)
    sftp.close()
    client.close()


if __name__ == "__main__":
    main()
