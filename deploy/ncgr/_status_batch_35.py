"""Quick status check for the NCGR 35-phenotype high-stringency batch."""
import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


_load_dotenv()
pwd = os.environ.get("NCGR_SSH_PASSWORD")
if not pwd:
    raise SystemExit(
        "NCGR_SSH_PASSWORD is not set.\n"
        "PowerShell:  $env:NCGR_SSH_PASSWORD = 'YOUR_PASSWORD'\n"
        "Or add to .env (gitignored):  NCGR_SSH_PASSWORD=YOUR_PASSWORD"
    )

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
cmd = f"""
echo '=== processes ==='
pgrep -af 'run_batch_35_n1000_evt005_native.sh' || echo 'batch script: not running'
pgrep -af '/home/jm/meme/bin/meme' || echo 'meme: not running'
pgrep -af 'tomtom|run_pipeline|fimo' | head -5 || true
echo
echo '=== batch log (tail) ==='
tail -n 25 {REMOTE}/logs/batch_35_n1000_evt005.log 2>/dev/null || echo 'no batch log'
echo
echo '=== completed run_summary count ==='
ls -1 {REMOTE}/data/output/*_meme_n1000_evt005/run_summary.json 2>/dev/null | wc -l
echo
echo '=== newest outputs ==='
ls -lt {REMOTE}/data/output/*_meme_n1000_evt005/run_summary.json 2>/dev/null | head -5
"""
_, o, e = c.exec_command(cmd, timeout=60)
print(o.read().decode())
err = e.read().decode()
if err.strip():
    print(err)
c.close()
