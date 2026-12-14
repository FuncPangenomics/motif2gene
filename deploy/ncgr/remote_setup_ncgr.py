#!/usr/bin/env python3
"""Upload Motif2Gene to NCGR and run first-time server setup.

Password via environment only (never commit):
  set NCGR_SSH_PASSWORD=...   (Windows)
  export NCGR_SSH_PASSWORD=... (Linux/macOS)

Usage (from repo root):
  python deploy/ncgr/remote_setup_ncgr.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

import paramiko

HOST = os.environ.get("NCGR_HOST", "skylight.ncgr.org")
PORT = int(os.environ.get("NCGR_PORT", "42935"))
USER = os.environ.get("NCGR_USER", "tvemuri")
REMOTE_DIR = os.environ.get("NCGR_REMOTE_DIR", "/home/tvemuri/Motif2Gene")
PASSWORD = os.environ.get("NCGR_SSH_PASSWORD", "")

REPO = Path(__file__).resolve().parents[2]
REF_DIR = Path(
    os.environ.get(
        "NCGR_REF_DIR",
        r"C:\Users\sriha\OneDrive\Documents\Thesis\FR_SEQUENCES\FR_SEQUENCES\ref",
    )
)
GFF_SRC = Path(os.environ.get("NCGR_GFF_SRC", REF_DIR / "saccharomyces_cerevisiae_R64-2-1_20150113.gff"))
FSA_SRC = Path(
    os.environ.get("NCGR_FSA_SRC", REF_DIR / "S288C_reference_sequence_R64-2-1_20150113.fsa")
)
YEAST_FSA_URL = (
    "https://sgd-archive.yeastgenome.org/sequence/S288C_reference/"
    "S288C_reference_sequence_R64-2-1_20150113.fsa"
)

CODE_ITEMS = [
    "motif2gene",
    "app.py",
    "run_pipeline.py",
    "Dockerfile",
    "docker-compose.yml",
    "requirements.txt",
    ".streamlit",
    "scripts",
    "README.md",
]

SKIP_NAMES = {
    "__pycache__",
    ".git",
    "pipeline_output",
    "pipeline_outputs_random_null",
    ".venv",
    "venv",
    "staging",
    "upload",
}

META_JSON = {
    "display_name": "Yeast-S288C_reference_sequence_R64-2-1_20150113",
    "fasta_filename": "reference.fasta",
    "gff_filename": "annotations.gff",
    "chrom_mapping": {
        "ref|NC_001133|": "chrI",
        "ref|NC_001134|": "chrII",
        "ref|NC_001135|": "chrIII",
        "ref|NC_001136|": "chrIV",
        "ref|NC_001137|": "chrV",
        "ref|NC_001138|": "chrVI",
        "ref|NC_001139|": "chrVII",
        "ref|NC_001140|": "chrVIII",
        "ref|NC_001141|": "chrIX",
        "ref|NC_001142|": "chrX",
        "ref|NC_001143|": "chrXI",
        "ref|NC_001144|": "chrXII",
        "ref|NC_001145|": "chrXIII",
        "ref|NC_001146|": "chrXIV",
        "ref|NC_001147|": "chrXV",
        "ref|NC_001148|": "chrXVI",
        "ref|NC_001224|": "chrmt",
    },
}


def _ignore_copy(_dir: str, names: list[str]) -> set[str]:
    ignored = set()
    for n in names:
        if n in SKIP_NAMES or n.endswith(".pyc"):
            ignored.add(n)
    return ignored


def _copytree_safe(src: Path, dest: Path) -> None:
    shutil.copytree(src, dest, ignore=_ignore_copy, dirs_exist_ok=False)


def _stage_tree(staging: Path) -> None:
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    for name in CODE_ITEMS:
        src = REPO / name
        if src.exists():
            dest = staging / name
            if src.is_dir():
                _copytree_safe(src, dest)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)

    # deploy/ncgr only (no staging subtree)
    ncgr_src = REPO / "deploy" / "ncgr"
    ncgr_dst = staging / "deploy" / "ncgr"
    ncgr_dst.parent.mkdir(parents=True, exist_ok=True)
    _copytree_safe(ncgr_src, ncgr_dst)

    regions = staging / "data" / "input" / "regions"
    regions.mkdir(parents=True)
    shutil.copy2(REPO / "YPETHANOL_top200_FR.fa", regions)
    for fa in (REPO / "random_baseline").glob("*.fa"):
        shutil.copy2(fa, regions)

    yeast = staging / "data" / "references" / "Yeast"
    yeast.mkdir(parents=True)
    if GFF_SRC.is_file():
        shutil.copy2(GFF_SRC, yeast / "annotations.gff")
    else:
        print(f"WARNING: GFF not found at {GFF_SRC}", file=sys.stderr)
    if FSA_SRC.is_file():
        shutil.copy2(FSA_SRC, yeast / "reference.fasta")
        print(f"Staged reference.fasta from {FSA_SRC} ({FSA_SRC.stat().st_size / 1e6:.1f} MB)")
    else:
        print(f"WARNING: FASTA not found at {FSA_SRC}", file=sys.stderr)
    (yeast / "meta.json").write_text(json.dumps(META_JSON, indent=2), encoding="utf-8")

    (staging / "data" / "output").mkdir(parents=True)
    (staging / "data" / "jaspar").mkdir(parents=True)


def _make_tar(staging: Path, tar_path: Path) -> None:
    with tarfile.open(tar_path, "w:gz") as tar:
        for item in staging.iterdir():
            tar.add(item, arcname=item.name)


def _run_remote(ssh: paramiko.SSHClient, cmd: str, timeout: int = 3600) -> tuple[int, str, str]:
    print(f"\n>>> {cmd}")
    _, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    code = stdout.channel.recv_exit_status()
    if out.strip():
        print(out.rstrip())
    if err.strip():
        print(err.rstrip(), file=sys.stderr)
    return code, out, err


def main() -> int:
    if not PASSWORD:
        print("Set NCGR_SSH_PASSWORD in the environment.", file=sys.stderr)
        return 1

    staging = REPO / "deploy" / "ncgr" / "staging" / "upload"
    _stage_tree(staging)

    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tar_path = Path(tmp.name)
    try:
        _make_tar(staging, tar_path)
        print(f"Created upload bundle: {tar_path} ({tar_path.stat().st_size / 1e6:.1f} MB)")

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        print(f"Connecting to {USER}@{HOST}:{PORT} ...")
        client.connect(
            HOST,
            port=PORT,
            username=USER,
            password=PASSWORD,
            timeout=60,
            allow_agent=False,
            look_for_keys=False,
        )

        sftp = client.open_sftp()
        remote_tar = f"{REMOTE_DIR}/motif2gene_bundle.tar.gz"
        _run_remote(client, f"mkdir -p {REMOTE_DIR}")
        print(f"Uploading to {remote_tar} ...")
        sftp.put(str(tar_path), remote_tar)
        sftp.close()

        extract = (
            f"cd {REMOTE_DIR} && "
            "tar -xzf motif2gene_bundle.tar.gz && "
            "rm -f motif2gene_bundle.tar.gz && "
            "mkdir -p data/output data/jaspar"
        )
        code, _, _ = _run_remote(client, extract)
        if code != 0:
            return code

        ref_setup = (
            f"cd {REMOTE_DIR}/data/references/Yeast && "
            "if [ ! -s reference.fasta ]; then "
            f"  wget -q -O reference.fasta '{YEAST_FSA_URL}' || "
            f"  curl -fsSL -o reference.fasta '{YEAST_FSA_URL}'; "
            "fi && "
            "test -s annotations.gff && test -s reference.fasta && "
            "ls -lh reference.fasta annotations.gff meta.json"
        )
        code, _, _ = _run_remote(client, ref_setup, timeout=600)
        if code != 0:
            print("Reference download failed; upload reference.fasta manually.", file=sys.stderr)

        _run_remote(client, "docker --version 2>/dev/null || echo 'DOCKER_MISSING'")
        _run_remote(client, "docker compose version 2>/dev/null || docker-compose --version 2>/dev/null || true")

        compose_up = (
            f"cd {REMOTE_DIR} && "
            "docker compose -f docker-compose.yml -f deploy/ncgr/docker-compose.ncgr.yml "
            "up --build -d 2>&1 | tail -30"
        )
        code, out, _ = _run_remote(client, compose_up, timeout=7200)
        if "DOCKER_MISSING" in out or code != 0:
            print(
                "\nDocker build/start may have failed or Docker is unavailable. "
                "SSH in and run compose manually; see deploy/ncgr/SETUP.md",
                file=sys.stderr,
            )

        _run_remote(
            client,
            f"ls -la {REMOTE_DIR}/data/input/regions/ | head -20 && "
            f"test -f {REMOTE_DIR}/data/references/Yeast/reference.fasta && echo REF_OK",
        )
        client.close()
        print("\nSetup upload complete.")
        print(f"SSH: ssh -p {PORT} {USER}@{HOST}")
        print(f"Tunnel UI: ssh -p {PORT} -L 8501:localhost:8501 {USER}@{HOST}")
        print("Then open http://localhost:8501")
        return 0
    finally:
        tar_path.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main() or 0)
