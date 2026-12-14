"""Pull YPACETATE + YPETHANOL nmotifs15 model/null summaries from NCGR."""
from __future__ import annotations

import json
import os
from pathlib import Path

import paramiko

REMOTE = "/home/tvemuri/Motif2Gene"
ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"C:\Users\sriha\Downloads\random_null_nmotifs15_summaries.json")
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


def load_summary(sftp: paramiko.SFTPClient, run: str) -> dict | None:
    raw = sftp_text(sftp, f"{REMOTE}/data/output/{run}/run_summary.json")
    return json.loads(raw) if raw else None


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
    sftp = c.open_sftp()

    # also check batch log / process
    _, o, _ = c.exec_command(
        f"pgrep -af run_batch_ypacetate_rand_nmotifs15 || echo NONE; "
        f"tail -n 25 {REMOTE}/logs/batch_ypacetate_rand_nmotifs15.log 2>/dev/null || echo NO_LOG",
        timeout=45,
    )
    status = o.read().decode()

    out: dict = {"status_tail": status, "phenotypes": {}}
    for pheno, model_run, null_prefix in [
        ("YPETHANOL", "YPETHANOL_top200_FR_nmotifs15", "YPETHANOL_rand200_seed"),
        ("YPACETATE", "YPACETATE_top200_FR_nmotifs15", "YPACETATE_rand200_seed"),
    ]:
        block = {"model": load_summary(sftp, model_run), "nulls": []}
        # also try high-stringency model for reference
        hs = load_summary(sftp, f"{pheno}_meme_n1000_evt005")
        block["model_n1000"] = hs
        for seed in SEEDS:
            for suffix in (f"{null_prefix}{seed}_nmotifs15", f"{null_prefix}{seed}"):
                s = load_summary(sftp, suffix)
                if s:
                    block["nulls"].append({"seed": seed, "run": suffix, "summary": s})
                    break
            else:
                block["nulls"].append({"seed": seed, "run": None, "summary": None})
        out["phenotypes"][pheno] = block

    sftp.close()
    c.close()
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(status)
    print("---")
    for pheno, block in out["phenotypes"].items():
        m = block["model"] or {}
        m2 = block["model_n1000"] or {}
        print(f"{pheno} model nmotifs15: {m}")
        print(f"{pheno} model n1000: aligned={m2.get('aligned_regions')} overlap={m2.get('regions_with_overlap')} tf={m2.get('tf_matches')}")
        tfs = []
        for n in block["nulls"]:
            s = n["summary"] or {}
            print(f"  seed {n['seed']}: {s.get('aligned_regions')}, {s.get('regions_with_overlap')}, tf={s.get('tf_matches')} run={n['run']}")
            if s.get("tf_matches") is not None:
                tfs.append(s["tf_matches"])
        if tfs:
            print(f"  null mean tf={sum(tfs)/len(tfs):.1f}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
