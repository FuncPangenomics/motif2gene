#!/usr/bin/env python3
"""
Cross-platform Bowtie2 wrapper.

Calls bowtie2-build and bowtie2 (expected to be on PATH inside Docker).
"""
import os
import shutil
import subprocess
import sys


def _find_executable(name):
    """Return path to *name* or raise if not found."""
    path = shutil.which(name)
    if path:
        return path
    raise FileNotFoundError(
        f"'{name}' not found on PATH. "
        "Make sure Bowtie2 is installed (it is pre-installed in the Docker image)."
    )


def build_index(reference_fasta, index_prefix, threads=4):
    """Run bowtie2-build to create a Bowtie2 index.

    Parameters
    ----------
    reference_fasta : str  – path to reference FASTA
    index_prefix : str     – output index prefix (directory created if needed)
    threads : int
    """
    exe = _find_executable("bowtie2-build")
    os.makedirs(os.path.dirname(index_prefix) or ".", exist_ok=True)

    cmd = [exe, "--threads", str(threads), reference_fasta, index_prefix]
    print(f"[bowtie2-build] {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"bowtie2-build failed (exit {result.returncode}):\n{result.stderr}"
        )
    print("[bowtie2-build] Done.")


def align(index_prefix, regions_fasta, output_sam, threads=4):
    """Run bowtie2 alignment.

    Parameters
    ----------
    index_prefix : str      – Bowtie2 index prefix
    regions_fasta : str     – query FASTA (important regions)
    output_sam : str        – output SAM path
    threads : int
    """
    exe = _find_executable("bowtie2")
    os.makedirs(os.path.dirname(output_sam) or ".", exist_ok=True)

    cmd = [
        exe,
        "-x", index_prefix,
        "-f",                  # FASTA input
        "-U", regions_fasta,
        "-S", output_sam,
        "--no-unal",
        "-p", str(threads),
    ]
    print(f"[bowtie2] {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"bowtie2 failed (exit {result.returncode}):\n{result.stderr}"
        )
    print(f"[bowtie2] Alignment written to {output_sam}")


def align_multi(index_prefix, regions_fasta, output_sam, k=10, threads=4):
    """Second Bowtie2 pass that reports up to *k* alignments per region (-k).

    The primary alignment (``align``) is left untouched; this pass is only used
    to find other genome locations that fit a region almost as well.
    """
    exe = _find_executable("bowtie2")
    os.makedirs(os.path.dirname(output_sam) or ".", exist_ok=True)
    cmd = [
        exe,
        "-x", index_prefix,
        "-f",
        "-U", regions_fasta,
        "-S", output_sam,
        "-k", str(k),
        "--no-unal",
        "-p", str(threads),
    ]
    print(f"[bowtie2 -k] {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"bowtie2 -k failed (exit {result.returncode}):\n{result.stderr}"
        )
    print(f"[bowtie2 -k] Multi-alignment written to {output_sam}")


# --- Standalone CLI ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Bowtie2 wrapper")
    sub = ap.add_subparsers(dest="command")

    b = sub.add_parser("build", help="Build index")
    b.add_argument("--reference", required=True)
    b.add_argument("--index-prefix", required=True)
    b.add_argument("--threads", type=int, default=4)

    a = sub.add_parser("align", help="Align reads")
    a.add_argument("--index-prefix", required=True)
    a.add_argument("--fasta", required=True)
    a.add_argument("--output-sam", required=True)
    a.add_argument("--threads", type=int, default=4)

    args = ap.parse_args()
    if args.command == "build":
        build_index(args.reference, args.index_prefix, args.threads)
    elif args.command == "align":
        align(args.index_prefix, args.fasta, args.output_sam, args.threads)
    else:
        ap.print_help()
        sys.exit(1)
