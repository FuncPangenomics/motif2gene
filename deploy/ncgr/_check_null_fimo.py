"""Check whether FIMO stats already exist for matched-null runs."""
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
import json, glob, statistics, os
for label, path in [
    ("n200", "/home/tvemuri/Motif2Gene/data/matched_null_n200/output"),
    ("n300_add", "/home/tvemuri/Motif2Gene/data/matched_null_n300_add/output"),
]:
    summaries = sorted(glob.glob(path + "/*/run_summary.json"))
    fimo_csvs = sorted(glob.glob(path + "/*/FIMO_Q001_Closest_Genes_Report.csv"))
    print(label, "summaries", len(summaries), "fimo_csv", len(fimo_csvs))
    sample = os.path.join(path, "set0001_seed1" if "n200" in label else "set0201_seed201")
    print("  sample files:", sorted(os.listdir(sample))[:25] if os.path.isdir(sample) else "missing")
    hits, uniq = [], []
    for p in summaries:
        d = json.load(open(p))
        hits.append(d.get("fimo_hits"))
        uniq.append(d.get("fimo_unique_motifs"))
    print("  fimo_hits none-count", sum(v is None for v in hits), "of", len(hits))
    hh = [v or 0 for v in hits]
    uu = [v or 0 for v in uniq]
    print("  fimo_hits mean", round(statistics.mean(hh), 2), "median", statistics.median(hh), "max", max(hh), "nonzero", sum(v > 0 for v in hh))
    print("  fimo_unique_motifs mean", round(statistics.mean(uu), 2), "median", statistics.median(uu), "max", max(uu), "nonzero", sum(v > 0 for v in uu))
# model case studies
for name in ["YPETHANOL_meme_n1000_evt005", "YPACETATE_meme_n1000_evt005"]:
    p = f"/home/tvemuri/Motif2Gene/data/output/{name}/run_summary.json"
    if os.path.isfile(p):
        d = json.load(open(p))
        print(name, {k: d.get(k) for k in ["fimo_hits", "fimo_unique_motifs", "tf_matches", "motifs_discovered", "aligned_regions"]})
    else:
        print(name, "missing summary")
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
