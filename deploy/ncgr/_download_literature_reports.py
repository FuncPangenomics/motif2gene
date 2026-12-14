import os
from pathlib import Path

import paramiko


HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE_BASE = "/home/tvemuri/Motif2Gene/data/output"
RUNS = [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
]
PATTERNS = ("literature_report_", "citation_verification")


def should_download(name: str) -> bool:
    return name.endswith(".md") and any(p in name for p in PATTERNS)


def main():
    password = os.environ.get("NCGR_SSH_PASSWORD")
    if not password:
        raise SystemExit("Set NCGR_SSH_PASSWORD before running.")

    local_root = Path.home() / "Downloads" / "Motif2Gene_literature_reports"
    local_root.mkdir(parents=True, exist_ok=True)

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST,
        port=PORT,
        username=USER,
        password=password,
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )
    sftp = client.open_sftp()

    downloaded = []
    for run in RUNS:
        remote_dir = f"{REMOTE_BASE}/{run}"
        local_dir = local_root / run
        local_dir.mkdir(parents=True, exist_ok=True)
        try:
            entries = sftp.listdir_attr(remote_dir)
        except OSError:
            print(f"skip missing run dir: {remote_dir}")
            continue
        for ent in entries:
            name = ent.filename
            if not should_download(name):
                continue
            remote_path = f"{remote_dir}/{name}"
            local_path = local_dir / name
            sftp.get(remote_path, str(local_path))
            downloaded.append(str(local_path))
            print(f"downloaded: {local_path}")

    sftp.close()
    client.close()

    print(f"\nTotal files downloaded: {len(downloaded)}")
    print(f"Local folder: {local_root}")


if __name__ == "__main__":
    main()
