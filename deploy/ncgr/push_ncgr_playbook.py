#!/usr/bin/env python3
"""Upload NCGR run guide + helper scripts (not deployment docs).

  set NCGR_SSH_PASSWORD=...
  python deploy/ncgr/push_ncgr_playbook.py
"""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import paramiko

HOST = os.environ.get("NCGR_HOST", "skylight.ncgr.org")
PORT = int(os.environ.get("NCGR_PORT", "42935"))
USER = os.environ.get("NCGR_USER", "tvemuri")
REMOTE = os.environ.get("NCGR_REMOTE_DIR", "/home/tvemuri/Motif2Gene")
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

UPLOADS: list[tuple[Path, str]] = [
    (REPO / "README_NCGR.md", f"{REMOTE}/README_NCGR.md"),
    (HERE / "NCGR_RUN.md", f"{REMOTE}/deploy/ncgr/NCGR_RUN.md"),
    (HERE / "run_on_ncgr_native.sh", f"{REMOTE}/deploy/ncgr/run_on_ncgr_native.sh"),
    (HERE / "run_batch_ypethanol_native.sh", f"{REMOTE}/deploy/ncgr/run_batch_ypethanol_native.sh"),
    (HERE / "fix_streamlit_deps_ncgr.sh", f"{REMOTE}/deploy/ncgr/fix_streamlit_deps_ncgr.sh"),
    (HERE / "run_streamlit_ncgr.sh", f"{REMOTE}/deploy/ncgr/run_streamlit_ncgr.sh"),
]


def main() -> int:
    pwd = os.environ.get("NCGR_SSH_PASSWORD", "")
    if not pwd:
        print("Set NCGR_SSH_PASSWORD, then re-run.", file=sys.stderr)
        return 1

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        HOST,
        port=PORT,
        username=USER,
        password=pwd,
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )
    sftp = c.open_sftp()
    for sub in ("deploy", "deploy/ncgr"):
        try:
            sftp.mkdir(f"{REMOTE}/{sub}")
        except OSError:
            pass

    for local, remote in UPLOADS:
        if not local.is_file():
            print(f"skip missing: {local}", file=sys.stderr)
            continue
        sftp.put(str(local), remote)
        if local.suffix == ".sh":
            sftp.chmod(
                remote,
                stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IROTH,
            )
        print(f"ok  {local.name} -> {remote}")

    sftp.close()
    _, o, _ = c.exec_command(
        f"ls -la {REMOTE}/README_NCGR.md {REMOTE}/deploy/ncgr/NCGR_RUN.md",
        timeout=30,
    )
    print(o.read().decode())
    c.close()
    print(f"\nTell users: ssh -p {PORT} {USER}@{HOST}")
    print(f"  cd {REMOTE} && less deploy/ncgr/NCGR_RUN.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
