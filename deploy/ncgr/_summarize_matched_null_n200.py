"""Summarize completed matched-null n200 runs on NCGR."""
from __future__ import annotations

import json
import os
from pathlib import Path
import statistics

import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene/data/matched_null_n200"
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
    password = os.environ["NCGR_SSH_PASSWORD"]
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        HOST, PORT, USER, password=password, timeout=90,
        banner_timeout=90, auth_timeout=90, allow_agent=False, look_for_keys=False,
    )
    command = f"""
python3 - <<'PY'
import json, glob, statistics
paths = sorted(glob.glob("{REMOTE}/output/*/run_summary.json"))
rows = []
for path in paths:
    with open(path) as fh:
        data = json.load(fh)
    rows.append(data)
print("completed", len(rows))
tfs = [r.get("tf_matches") or 0 for r in rows]
motifs = [r.get("motifs_discovered") or 0 for r in rows]
aligned = [r.get("aligned_regions") or 0 for r in rows]
overlap = [r.get("regions_with_overlap") or 0 for r in rows]
print("aligned mean", round(statistics.mean(aligned), 2), "min", min(aligned), "max", max(aligned))
print("overlap mean", round(statistics.mean(overlap), 2), "min", min(overlap), "max", max(overlap))
print("motifs mean", round(statistics.mean(motifs), 2), "median", statistics.median(motifs), "min", min(motifs), "max", max(motifs), "nonzero", sum(m > 0 for m in motifs))
print("tf mean", round(statistics.mean(tfs), 2), "median", statistics.median(tfs), "min", min(tfs), "max", max(tfs), "nonzero", sum(t > 0 for t in tfs))
print("tf >= 60", sum(t >= 60 for t in tfs), "tf >= 30", sum(t >= 30 for t in tfs))
print("top_tf", sorted(tfs, reverse=True)[:10])
PY
"""
    _, stdout, stderr = client.exec_command(command, timeout=120)
    stdout.channel.recv_exit_status()
    print(stdout.read().decode())
    err = stderr.read().decode().strip()
    if err:
        print(err)
    client.close()


if __name__ == "__main__":
    main()
