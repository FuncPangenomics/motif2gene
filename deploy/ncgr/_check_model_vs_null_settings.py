"""Check MEME settings for model vs paper null on NCGR."""
from __future__ import annotations

import os
from pathlib import Path

import paramiko

HOST, PORT, USER = "skylight.ncgr.org", 42935, "tvemuri"
REMOTE = "/home/tvemuri/Motif2Gene"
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
    command = r"""
python3 - <<'PY'
import json, os, re, glob
base = "/home/tvemuri/Motif2Gene/data/output"
candidates = [
    "YPETHANOL_meme_n1000_evt005",
    "YPACETATE_meme_n1000_evt005",
    "YPETHANOL_top200_FR_nmotifs15",
    "YPACETATE_top200_FR_nmotifs15",
    "YPETHANOL_top200_FR",
    "YPACETATE_top200_FR",
]
print("=== run_summary / meme command lines ===")
for name in candidates:
    d = os.path.join(base, name)
    if not os.path.isdir(d):
        print(f"MISSING {name}")
        continue
    summary = os.path.join(d, "run_summary.json")
    meme_txt = os.path.join(d, "meme_output", "meme.txt")
    meme_xml = os.path.join(d, "meme_output", "meme.xml")
    print(f"\n-- {name} --")
    if os.path.isfile(summary):
        data = json.load(open(summary))
        keys = ["aligned_regions", "regions_with_overlap", "motifs_discovered", "tf_matches", "total_input_regions"]
        print("summary:", {k: data.get(k) for k in keys})
    else:
        print("no run_summary.json")
    # MEME command / settings from meme.txt header
    path = meme_txt if os.path.isfile(meme_txt) else None
    if path:
        text = open(path, errors="ignore").read(8000)
        cmd = re.search(r"command:\s*(.*)", text)
        nmotifs = re.search(r"-nmotifs\s+(\d+)", text)
        evt = re.search(r"-evt\s+([\d.eE+-]+)", text)
        nmot = re.search(r"nmotifs\s*=\s*(\d+)", text)
        print("nmotifs flag:", nmotifs.group(1) if nmotifs else nmot.group(1) if nmot else "?")
        print("evt flag:", evt.group(1) if evt else "not set / default")
        if cmd:
            print("command:", cmd.group(1)[:300])
        motifs = sum(1 for line in open(path, errors="ignore") if line.startswith("MOTIF "))
        print("MOTIF lines:", motifs)
    else:
        print("no meme.txt")
# also list a few random null dirs that might be the paper n=50
print("\n=== dirs that look like random nulls ===")
for path in sorted(glob.glob(base + "/*rand*"))[:30]:
    print(os.path.basename(path))
print("count rand dirs", len(glob.glob(base + "/*rand*")))
print("count random_null", len(glob.glob("/home/tvemuri/Motif2Gene/data/**/random*", recursive=True)))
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
