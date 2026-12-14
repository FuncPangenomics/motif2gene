"""Summarize completed CSV+GC null runs on NCGR (partial OK)."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[2]
REMOTE = "/home/tvemuri/Motif2Gene/data/matched_null_csv_gc_n200/output"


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
    remote = f"""
python3 <<'PY'
import json, glob, statistics
rows = [json.load(open(p)) for p in sorted(glob.glob("{REMOTE}/*/run_summary.json"))]
print("completed", len(rows))
if not rows:
    raise SystemExit
def stats(key):
    vals = [r.get(key) or 0 for r in rows]
    return vals
for key in ["aligned_regions", "regions_with_overlap", "motifs_discovered", "tf_matches", "fimo_hits", "fimo_unique_motifs"]:
    vals = stats(key)
    print(key, "mean", round(statistics.mean(vals), 2), "median", statistics.median(vals),
          "min", min(vals), "max", max(vals), "nonzero", sum(v > 0 for v in vals))
tfs = stats("tf_matches")
print("tf>=60", sum(t >= 60 for t in tfs), "tf>=30", sum(t >= 30 for t in tfs))
fimos = stats("fimo_hits")
print("fimo>=30", sum(v >= 30 for v in fimos), "fimo>=2", sum(v >= 2 for v in fimos))
print("top_tf", sorted(tfs, reverse=True)[:10])
print("top_fimo", sorted(fimos, reverse=True)[:10])
PY
"""
    _, stdout, stderr = client.exec_command(remote, timeout=120)
    stdout.channel.recv_exit_status()
    print(stdout.read().decode())
    err = stderr.read().decode().strip()
    if err:
        print(err)
    client.close()


if __name__ == "__main__":
    main()
