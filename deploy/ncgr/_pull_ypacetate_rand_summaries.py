"""Pull YPACETATE model + random-null run summaries from NCGR via SFTP."""
from __future__ import annotations

import json
import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"C:\Users\sriha\Downloads\ypacetate_rand_n1000_evt005_summaries.json")
SEEDS = (42, 137, 256, 999, 2026)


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


def sftp_text(sftp: paramiko.SFTPClient, path: str) -> str | None:
    try:
        with sftp.open(path, "r") as f:
            return f.read().decode("utf-8", errors="replace")
    except (OSError, IOError, FileNotFoundError):
        return None


def sftp_size(sftp: paramiko.SFTPClient, path: str) -> int | None:
    try:
        return sftp.stat(path).st_size
    except (OSError, IOError, FileNotFoundError):
        return None


def main() -> None:
    load_dotenv()
    pwd = os.environ["NCGR_SSH_PASSWORD"]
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
    sftp = c.open_sftp()
    out: dict = {"model": None, "nulls": []}

    model_raw = sftp_text(sftp, f"{REMOTE}/data/output/YPACETATE_meme_n1000_evt005/run_summary.json")
    if model_raw:
        out["model"] = json.loads(model_raw)

    for s in SEEDS:
        run = f"YPACETATE_rand200_seed{s}_meme_n1000_evt005"
        row: dict = {"seed": s, "dir": run}
        summary_raw = sftp_text(sftp, f"{REMOTE}/data/output/{run}/run_summary.json")
        row["summary"] = json.loads(summary_raw) if summary_raw else None
        meme_txt = sftp_text(sftp, f"{REMOTE}/data/output/{run}/meme_output/meme.txt")
        if meme_txt:
            row["motif_lines"] = sum(1 for ln in meme_txt.splitlines() if ln.startswith("MOTIF "))
        else:
            row["motif_lines"] = None
        row["meme_xml_bytes"] = sftp_size(sftp, f"{REMOTE}/data/output/{run}/meme_output/meme.xml")
        log = sftp_text(sftp, f"{REMOTE}/logs/{run}.log")
        if log:
            row["log_chars"] = len(log)
            row["log_head"] = log[:800]
            row["log_tail"] = log[-1000:]
        out["nulls"].append(row)

    sftp.close()
    c.close()
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    print("MODEL:", out.get("model"))
    tfs = []
    for n in out["nulls"]:
        s = n.get("summary") or {}
        tf = s.get("tf_matches")
        tfs.append(tf)
        print(
            f"seed {n['seed']}: aligned={s.get('aligned_regions')} "
            f"overlap={s.get('regions_with_overlap')} motifs={s.get('motifs_discovered')} "
            f"tf={tf} motif_lines={n.get('motif_lines')} xml_bytes={n.get('meme_xml_bytes')}"
        )
        if n.get("log_head"):
            print("  log_head:", repr(n["log_head"][:200]))
        if n.get("log_tail"):
            print("  log_tail:", repr(n["log_tail"][-300:]))
    valid = [t for t in tfs if isinstance(t, (int, float))]
    if valid:
        print(f"null TF mean={sum(valid)/len(valid):.2f} range={min(valid)}-{max(valid)}")
    else:
        print("No valid TF counts — check logs.")


if __name__ == "__main__":
    main()
