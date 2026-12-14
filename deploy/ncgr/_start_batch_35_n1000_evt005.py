"""Upload high-stringency 35-phenotype batch script and start it with nohup on NCGR."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
LOCAL_SCRIPT = Path(__file__).resolve().parent / "run_batch_35_n1000_evt005_native.sh"
REMOTE_SCRIPT = f"{REMOTE}/deploy/ncgr/run_batch_35_n1000_evt005_native.sh"
LOG = f"{REMOTE}/logs/batch_35_n1000_evt005.log"


def main() -> None:
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, PORT, USER, password=pwd, timeout=60, allow_agent=False, look_for_keys=False)

    s = c.open_sftp()
    # ensure deploy dir
    _, o, _ = c.exec_command(f"mkdir -p {REMOTE}/deploy/ncgr {REMOTE}/logs", timeout=60)
    o.channel.recv_exit_status()
    s.put(str(LOCAL_SCRIPT), REMOTE_SCRIPT)
    s.close()
    print("uploaded", REMOTE_SCRIPT)

    # Don't start a second batch if one is already running
    _, o, _ = c.exec_command(
        "pgrep -af 'run_batch_35_n1000_evt005_native' || true",
        timeout=60,
    )
    existing = o.read().decode().strip()
    if existing and "run_batch_35_n1000_evt005_native.sh" in existing:
        print("ALREADY RUNNING:\n", existing)
        c.close()
        return

    # Fully detach so paramiko does not wait for the long batch.
    launch = (
        f"chmod +x {REMOTE_SCRIPT} && "
        f"cd {REMOTE} && "
        f"setsid env FIMO_P1E4=1 {REMOTE_SCRIPT} > {LOG} 2>&1 < /dev/null & "
        f"echo STARTED_PID=$!"
    )
    _, o, e = c.exec_command(launch, timeout=60)
    print(o.read().decode())
    err = e.read().decode()
    if err.strip():
        print("stderr:", err)

    _, o2, _ = c.exec_command(
        f"sleep 1; pgrep -af run_batch_35_n1000_evt005_native || echo NOT_FOUND; "
        f"tail -n 30 {LOG} || true",
        timeout=60,
    )
    print(o2.read().decode())
    c.close()
    print(f"monitor log: {LOG}")


if __name__ == "__main__":
    main()
