"""Upload YPACETATE random FASTAs + batch script; start high-stringency null batch on NCGR."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]
LOCAL_RAND = ROOT / "random_baseline"
SEEDS = [42, 137, 256, 999, 2026]
SCRIPT = Path(__file__).resolve().parent / "run_batch_ypacetate_rand_n1000_evt005_native.sh"
REMOTE_SCRIPT = f"{REMOTE}/deploy/ncgr/run_batch_ypacetate_rand_n1000_evt005_native.sh"
LOG = f"{REMOTE}/logs/batch_ypacetate_rand_n1000_evt005.log"


def load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    load_dotenv()
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, PORT, USER, password=pwd, timeout=60, allow_agent=False, look_for_keys=False)

    _, o, _ = c.exec_command(
        f"mkdir -p {REMOTE}/data/input/regions {REMOTE}/deploy/ncgr {REMOTE}/logs",
        timeout=60,
    )
    o.channel.recv_exit_status()

    s = c.open_sftp()
    for seed in SEEDS:
        name = f"YPACETATE_top200_FR_random200_seed{seed}.fa"
        loc = LOCAL_RAND / name
        if not loc.is_file():
            raise SystemExit(f"missing local fasta: {loc}")
        dest = f"{REMOTE}/data/input/regions/{name}"
        print("upload", name)
        s.put(str(loc), dest)
    s.put(str(SCRIPT), REMOTE_SCRIPT)
    s.close()
    print("uploaded script")

    _, o, _ = c.exec_command(
        "pgrep -af run_batch_ypacetate_rand_n1000_evt005_native || true",
        timeout=60,
    )
    existing = o.read().decode()
    if "run_batch_ypacetate_rand_n1000_evt005_native.sh" in existing:
        print("ALREADY RUNNING:\n", existing)
        c.close()
        return

    launch = (
        f"chmod +x {REMOTE_SCRIPT} && "
        f"cd {REMOTE} && "
        f"setsid {REMOTE_SCRIPT} > {LOG} 2>&1 < /dev/null & "
        f"echo STARTED_PID=$!"
    )
    _, o, e = c.exec_command(launch, timeout=60)
    print(o.read().decode())
    err = e.read().decode()
    if err.strip():
        print("stderr:", err)

    _, o2, _ = c.exec_command(
        f"sleep 2; pgrep -af run_batch_ypacetate_rand_n1000_evt005_native || echo NOT_FOUND; "
        f"tail -n 20 {LOG} || true",
        timeout=60,
    )
    print(o2.read().decode())
    c.close()
    print(f"monitor: {LOG}")


if __name__ == "__main__":
    main()
