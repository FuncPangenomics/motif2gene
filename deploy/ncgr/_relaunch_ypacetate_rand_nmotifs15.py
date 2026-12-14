"""Check / relaunch YPACETATE nmotifs15 batch on NCGR."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = f"{REMOTE}/deploy/ncgr/run_batch_ypacetate_rand_nmotifs15_native.sh"
LOG = f"{REMOTE}/logs/batch_ypacetate_rand_nmotifs15.log"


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


def run(c: paramiko.SSHClient, cmd: str, timeout: int = 60) -> str:
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode()
    err = e.read().decode()
    return out + (("\nSTDERR:\n" + err) if err.strip() else "")


def main() -> None:
    load_dotenv()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(
        "skylight.ncgr.org",
        42935,
        "tvemuri",
        password=os.environ["NCGR_SSH_PASSWORD"],
        timeout=60,
        allow_agent=False,
        look_for_keys=False,
    )

    print("=== processes ===")
    print(run(c, "pgrep -af ypacetate_rand_nmotifs15 || echo NONE"))
    print(run(c, "pgrep -af 'run_on_ncgr_native|MEME_NMOTIFS' || true"))
    print("=== log ===")
    print(run(c, f"tail -n 50 {LOG} 2>/dev/null || echo NO_LOG"))
    print("=== summaries ===")
    print(
        run(
            c,
            f"ls -1 {REMOTE}/data/output/YPACETATE_*nmotifs15/run_summary.json 2>/dev/null || echo NO_SUMMARIES",
        )
    )
    print("=== script CRLF check ===")
    print(
        run(
            c,
            f"sed -i 's/\\r$//' {SCRIPT} {REMOTE}/deploy/ncgr/run_on_ncgr_native.sh; "
            f"chmod +x {SCRIPT} {REMOTE}/deploy/ncgr/run_on_ncgr_native.sh; "
            f"head -n 3 {SCRIPT}",
        )
    )

    procs = run(c, "pgrep -af run_batch_ypacetate_rand_nmotifs15_native || true")
    if "run_batch_ypacetate_rand_nmotifs15_native.sh" in procs:
        print("ALREADY RUNNING")
        c.close()
        return

    print("=== launching ===")
    # nohup + disown; don't wait on batch
    launch = (
        f"cd {REMOTE} && "
        f"nohup bash {SCRIPT} > {LOG} 2>&1 < /dev/null & "
        f"echo STARTED_PID=$!; sleep 2; "
        f"pgrep -af run_batch_ypacetate_rand_nmotifs15_native || echo NOT_FOUND; "
        f"tail -n 20 {LOG} || true"
    )
    print(run(c, launch, timeout=30))
    c.close()
    print(f"monitor: {LOG}")


if __name__ == "__main__":
    main()
