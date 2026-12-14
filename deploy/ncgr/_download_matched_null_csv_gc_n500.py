"""Download CSV+GC null run outputs (n200 + n300_add) into one local folder."""
from __future__ import annotations

import os
import tarfile
from pathlib import Path

import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
REMOTE_DIRS = [
    f"{REMOTE}/data/matched_null_csv_gc_n200",
    f"{REMOTE}/data/matched_null_csv_gc_n300_add",
]
ROOT = Path(__file__).resolve().parents[2]
LOCAL_DIR = ROOT / "matched_null_csv_gc_n500_downloads"
REMOTE_TGZ = f"{REMOTE}/data/_matched_null_csv_gc_n500_download.tgz"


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
    password = os.environ["NCGR_SSH_PASSWORD"]
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST, PORT, USER, password=password, timeout=90,
        banner_timeout=90, auth_timeout=90, allow_agent=False, look_for_keys=False,
    )

    def run(command: str, timeout: int = 600) -> str:
        _, stdout, stderr = client.exec_command(command, timeout=timeout)
        stdout.channel.settimeout(timeout)
        code = stdout.channel.recv_exit_status()
        text = stdout.read().decode() + stderr.read().decode()
        print(text)
        if code != 0:
            raise SystemExit(f"remote command failed ({code}): {command}")
        return text

    print("Remote sizes:")
    run(
        "du -sh "
        + " ".join(REMOTE_DIRS)
        + f"; find {REMOTE_DIRS[0]}/output {REMOTE_DIRS[1]}/output -name run_summary.json | wc -l"
    )

    # Keep run products, drop bulky Bowtie2 indices / SAM to keep the archive usable.
    # Still includes FASTA inputs, summaries, MEME/TOMTOM/FIMO, BED/CSV reports, logs.
    exclude = " ".join(
        [
            "--exclude='*/bt2_index*'",
            "--exclude='*/aligned.sam'",
            "--exclude='*/input_n*.tgz'",
            "--exclude='*/_upload*'",
        ]
    )
    print("Creating remote archive (excluding bt2 indices and SAM)...")
    run(
        f"rm -f {REMOTE_TGZ} && "
        f"tar -czf {REMOTE_TGZ} {exclude} "
        f"-C {REMOTE}/data matched_null_csv_gc_n200 matched_null_csv_gc_n300_add && "
        f"ls -lh {REMOTE_TGZ}",
        timeout=3600,
    )

    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    local_tgz = LOCAL_DIR / "matched_null_csv_gc_n500.tgz"
    print(f"Downloading to {local_tgz} ...")
    sftp = client.open_sftp()
    sftp.get(REMOTE_TGZ, str(local_tgz))
    sftp.close()
    print(f"Downloaded {local_tgz.stat().st_size:,} bytes")

    print("Extracting...")
    with tarfile.open(local_tgz, "r:gz") as tar:
        tar.extractall(LOCAL_DIR)

    run(f"rm -f {REMOTE_TGZ}")
    client.close()

    n200 = len(list((LOCAL_DIR / "matched_null_csv_gc_n200" / "output").glob("*/run_summary.json")))
    n300 = len(list((LOCAL_DIR / "matched_null_csv_gc_n300_add" / "output").glob("*/run_summary.json")))
    print(f"Local folder: {LOCAL_DIR}")
    print(f"Summaries extracted: n200={n200}, n300_add={n300}, total={n200 + n300}")


if __name__ == "__main__":
    main()
