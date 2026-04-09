#!/usr/bin/env python3
"""
Persistent storage for reference genomes and JASPAR databases.

Data layout on the Docker volume:
    /app/data/references/<name>/meta.json + reference.fasta + annotations.gff
    /app/data/jaspar/<filename>.meme
"""
import json
import os
import shutil
from typing import Optional

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DATA_ROOT = os.environ.get("PIPELINE_DATA", "/app/data")
REF_DIR = os.path.join(DATA_ROOT, "references")
JASPAR_DIR = os.path.join(DATA_ROOT, "jaspar")

# Bundled JASPAR (downloaded during Docker build)
BUNDLED_JASPAR = os.environ.get("JASPAR_DB", "/opt/jaspar/JASPAR2024_CORE_fungi.meme")

# Yeast chromosome mapping (NCBI accession -> friendly name).
# Only needed because yeast FASTA uses accessions but GFF uses chrI/chrII/etc.
YEAST_CHROM_MAPPING = {
    "ref|NC_001133|": "chrI",  "ref|NC_001134|": "chrII",
    "ref|NC_001135|": "chrIII","ref|NC_001136|": "chrIV",
    "ref|NC_001137|": "chrV",  "ref|NC_001138|": "chrVI",
    "ref|NC_001139|": "chrVII","ref|NC_001140|": "chrVIII",
    "ref|NC_001141|": "chrIX", "ref|NC_001142|": "chrX",
    "ref|NC_001143|": "chrXI", "ref|NC_001144|": "chrXII",
    "ref|NC_001145|": "chrXIII","ref|NC_001146|": "chrXIV",
    "ref|NC_001147|": "chrXV", "ref|NC_001148|": "chrXVI",
    "ref|NC_001224|": "chrmt",
}


def _ensure_dirs():
    os.makedirs(REF_DIR, exist_ok=True)
    os.makedirs(JASPAR_DIR, exist_ok=True)


# ===================================================================
# Reference Genomes
# ===================================================================

def list_references() -> list[dict]:
    """Return list of stored reference profiles sorted by name."""
    _ensure_dirs()
    refs = []
    for name in sorted(os.listdir(REF_DIR)):
        meta_path = os.path.join(REF_DIR, name, "meta.json")
        if os.path.isfile(meta_path):
            with open(meta_path) as f:
                meta = json.load(f)
            meta["_name"] = name
            meta["_dir"] = os.path.join(REF_DIR, name)
            meta["_fasta"] = os.path.join(REF_DIR, name, "reference.fasta")
            meta["_gff"] = os.path.join(REF_DIR, name, "annotations.gff")
            meta["_has_fasta"] = os.path.isfile(meta["_fasta"])
            meta["_has_gff"] = os.path.isfile(meta["_gff"])
            refs.append(meta)
    return refs


def get_reference(name: str) -> Optional[dict]:
    """Get a single reference by name."""
    for ref in list_references():
        if ref["_name"] == name:
            return ref
    return None


def save_reference(name: str, display_name: str,
                   fasta_bytes: Optional[bytes], fasta_filename: str,
                   gff_bytes: Optional[bytes], gff_filename: str,
                   chrom_mapping: dict = None):
    """Create or update a stored reference genome."""
    _ensure_dirs()
    ref_dir = os.path.join(REF_DIR, name)
    os.makedirs(ref_dir, exist_ok=True)

    # Save files
    if fasta_bytes:
        with open(os.path.join(ref_dir, "reference.fasta"), "wb") as f:
            f.write(fasta_bytes)
    if gff_bytes:
        with open(os.path.join(ref_dir, "annotations.gff"), "wb") as f:
            f.write(gff_bytes)

    # Save metadata
    meta = {
        "display_name": display_name,
        "fasta_filename": fasta_filename,
        "gff_filename": gff_filename,
        "chrom_mapping": chrom_mapping or {},
    }
    with open(os.path.join(ref_dir, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)


def delete_reference(name: str):
    ref_dir = os.path.join(REF_DIR, name)
    if os.path.isdir(ref_dir):
        shutil.rmtree(ref_dir, ignore_errors=True)


# ===================================================================
# JASPAR Databases
# ===================================================================

def list_jaspar_dbs() -> list[dict]:
    """Return list of available JASPAR databases (bundled + user-uploaded)."""
    _ensure_dirs()
    dbs = []

    # Bundled
    if os.path.isfile(BUNDLED_JASPAR):
        dbs.append({
            "name": "JASPAR 2024 CORE Fungi (default)",
            "path": BUNDLED_JASPAR,
            "size_kb": os.path.getsize(BUNDLED_JASPAR) / 1024,
            "deletable": False,
        })

    # User-uploaded
    for fn in sorted(os.listdir(JASPAR_DIR)):
        fp = os.path.join(JASPAR_DIR, fn)
        if os.path.isfile(fp):
            dbs.append({
                "name": fn,
                "path": fp,
                "size_kb": os.path.getsize(fp) / 1024,
                "deletable": True,
            })
    return dbs


def save_jaspar_db(filename: str, data: bytes) -> str:
    """Save a user-uploaded JASPAR database. Returns the stored path."""
    _ensure_dirs()
    path = os.path.join(JASPAR_DIR, filename)
    with open(path, "wb") as f:
        f.write(data)
    return path


def delete_jaspar_db(filename: str):
    path = os.path.join(JASPAR_DIR, filename)
    if os.path.isfile(path):
        os.remove(path)


def get_default_jaspar() -> Optional[str]:
    """Return path to the default JASPAR database."""
    if os.path.isfile(BUNDLED_JASPAR):
        return BUNDLED_JASPAR
    dbs = list_jaspar_dbs()
    return dbs[0]["path"] if dbs else None
