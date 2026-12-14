"""Summarize n300_add and combined n200+n300_add on NCGR."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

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
    remote = r"""
python3 <<'PY'
import json, glob, statistics
for label, path in [
    ("n300_add", "/home/tvemuri/Motif2Gene/data/matched_null_n300_add/output"),
    ("n200", "/home/tvemuri/Motif2Gene/data/matched_null_n200/output"),
]:
    rows = [json.load(open(p)) for p in sorted(glob.glob(path + "/*/run_summary.json"))]
    tfs = [r.get("tf_matches") or 0 for r in rows]
    motifs = [r.get("motifs_discovered") or 0 for r in rows]
    aligned = [r.get("aligned_regions") or 0 for r in rows]
    ov = [r.get("regions_with_overlap") or 0 for r in rows]
    print(label, "completed", len(rows))
    print("  aligned mean", round(statistics.mean(aligned), 2), "min", min(aligned), "max", max(aligned))
    print("  overlap mean", round(statistics.mean(ov), 2), "min", min(ov), "max", max(ov))
    print("  motifs mean", round(statistics.mean(motifs), 2), "median", statistics.median(motifs), "max", max(motifs), "nonzero", sum(m > 0 for m in motifs))
    print("  tf mean", round(statistics.mean(tfs), 2), "median", statistics.median(tfs), "max", max(tfs), "nonzero", sum(t > 0 for t in tfs))
    print("  tf>=60", sum(t >= 60 for t in tfs), "tf>=30", sum(t >= 30 for t in tfs))
all_rows = []
for path in [
    "/home/tvemuri/Motif2Gene/data/matched_null_n200/output",
    "/home/tvemuri/Motif2Gene/data/matched_null_n300_add/output",
]:
    all_rows += [json.load(open(p)) for p in sorted(glob.glob(path + "/*/run_summary.json"))]
tfs = [r.get("tf_matches") or 0 for r in all_rows]
motifs = [r.get("motifs_discovered") or 0 for r in all_rows]
print("COMBINED_500", len(all_rows))
print("  tf mean", round(statistics.mean(tfs), 2), "max", max(tfs), "nonzero", sum(t > 0 for t in tfs))
print("  motifs mean", round(statistics.mean(motifs), 2), "max", max(motifs), "nonzero", sum(m > 0 for m in motifs))
print("  tf>=60", sum(t >= 60 for t in tfs), "tf>=30", sum(t >= 30 for t in tfs))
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
