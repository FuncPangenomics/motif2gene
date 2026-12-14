"""Validate that NCGR has all 35 phenotype region FASTAs; upload any missing from local."""
from __future__ import annotations

import csv
import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
REMOTE_REGIONS = f"{REMOTE}/data/input/regions"
LOCAL_DIR = Path(r"C:\Users\sriha\OneDrive\Documents\Top200Regions_35Pheno")
MANIFEST = Path(r"C:\Users\sriha\OneDrive\Documents\DIS_SPRING\batch_manifest_top200_35.csv")
HOST = "skylight.ncgr.org"
PORT = 42935
USER = "tvemuri"


def phenotype_fastas() -> list[str]:
    names = []
    with MANIFEST.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            # YPACETATE_top200_FR -> YPACETATE_top200_FR.fa
            names.append(f"{row['name']}.fa")
    return names


def main() -> None:
    pwd = os.environ["NCGR_SSH_PASSWORD"]
    wanted = phenotype_fastas()
    print(f"manifest phenotypes: {len(wanted)}")

    local_missing = [n for n in wanted if not (LOCAL_DIR / n).is_file()]
    if local_missing:
        print("LOCAL MISSING:")
        for n in local_missing:
            print(" ", n)
    else:
        print("local: all 35 FASTAs present in", LOCAL_DIR)

    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, PORT, USER, password=pwd, timeout=60, allow_agent=False, look_for_keys=False)

    # List remote region files
    _, o, e = c.exec_command(
        f"ls -1 {REMOTE_REGIONS}/*_top200_FR.fa 2>/dev/null | xargs -n1 basename; "
        f"echo '---'; "
        f"ls -1 {REMOTE_REGIONS} | wc -l",
        timeout=120,
    )
    out = o.read().decode()
    err = e.read().decode()
    if err.strip():
        print("stderr:", err)

    remote_set = set()
    for line in out.splitlines():
        line = line.strip()
        if line.endswith("_top200_FR.fa"):
            remote_set.add(line)

    print(f"remote *_top200_FR.fa count: {len(remote_set)}")
    remote_missing = [n for n in wanted if n not in remote_set]
    remote_extra = sorted(remote_set - set(wanted))

    if remote_missing:
        print(f"REMOTE MISSING ({len(remote_missing)}):")
        for n in remote_missing:
            print(" ", n)
    else:
        print("remote: all 35 manifest FASTAs present")

    if remote_extra:
        print(f"remote extra top200 FR files ({len(remote_extra)}):")
        for n in remote_extra[:20]:
            print(" ", n)
        if len(remote_extra) > 20:
            print("  ...")

    # Upload missing if local has them
    uploaded = []
    if remote_missing:
        s = c.open_sftp()
        try:
            s.stat(REMOTE_REGIONS)
        except FileNotFoundError:
            # create via ssh
            c.exec_command(f"mkdir -p {REMOTE_REGIONS}", timeout=60)
        for n in remote_missing:
            loc = LOCAL_DIR / n
            if not loc.is_file():
                print("skip upload (no local):", n)
                continue
            dest = f"{REMOTE_REGIONS}/{n}"
            print("uploading", n, "...")
            s.put(str(loc), dest)
            uploaded.append(n)
        s.close()
        print(f"uploaded {len(uploaded)} files")

    # Re-validate after upload
    _, o2, _ = c.exec_command(
        " && ".join([f"test -f {REMOTE_REGIONS}/{n}" for n in wanted]) + " && echo ALL_OK || echo MISSING_REMAIN",
        timeout=120,
    )
    status = o2.read().decode().strip()
    print("final check:", status)

    # Sequence counts (should be 200 each)
    cmd_counts = (
        f"cd {REMOTE_REGIONS} && "
        "for f in " + " ".join(wanted) + "; do "
        "n=$(grep -c '^>' \"$f\" 2>/dev/null || echo 0); "
        "echo \"$n $f\"; "
        "done"
    )
    _, o3, _ = c.exec_command(cmd_counts, timeout=180)
    counts = o3.read().decode().strip().splitlines()
    bad = []
    for line in counts:
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        n, name = parts
        if n != "200":
            bad.append(line)
    print(f"sequence-count check: {len(counts)} files")
    if bad:
        print("UNEXPECTED counts:")
        for line in bad:
            print(" ", line)
    else:
        print("all files have 200 sequences")

    c.close()


if __name__ == "__main__":
    main()
