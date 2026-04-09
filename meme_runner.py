#!/usr/bin/env python3
"""
MEME Suite wrapper.

Calls `meme` and `tomtom` (expected to be on PATH inside Docker).
"""
import os
import shutil
import subprocess
import sys


def _find_executable(name):
    path = shutil.which(name)
    if path:
        return path
    raise FileNotFoundError(
        f"'{name}' not found on PATH. "
        "Make sure MEME Suite is installed (it is pre-installed in the Docker image)."
    )


def run_meme(regions_fasta, output_dir, nmotifs=15, minw=6, maxw=20):
    """Run MEME motif discovery.

    Parameters
    ----------
    regions_fasta : str  – input FASTA with important regions
    output_dir : str     – MEME output directory (will be created)
    nmotifs : int        – number of motifs to find
    minw, maxw : int     – min/max motif width
    """
    exe = _find_executable("meme")

    # Always use -oc (overwrite-create) to avoid "directory exists" errors
    cmd = [
        exe,
        regions_fasta,
        "-dna",
        "-mod", "zoops",
        "-nmotifs", str(nmotifs),
        "-minw", str(minw),
        "-maxw", str(maxw),
        "-oc", output_dir,
    ]
    print(f"[meme] {' '.join(cmd)}")

    result = subprocess.run(cmd, capture_output=True, text=True)

    # Save full STDERR to a log file for debugging (MEME dumps all progress to stderr)
    log_path = os.path.join(output_dir, "meme_stderr.log")
    os.makedirs(output_dir, exist_ok=True)
    try:
        with open(log_path, "w") as f:
            f.write(result.stderr or "")
    except OSError:
        pass

    meme_xml = os.path.join(output_dir, "meme.xml")
    meme_txt = os.path.join(output_dir, "meme.txt")

    if result.returncode != 0:
        # MEME writes all progress to stderr and may exit non-zero even when
        # it produced valid output (e.g. couldn't find all requested motifs).
        # If the output file exists, treat it as a (partial) success.
        if os.path.isfile(meme_xml) or os.path.isfile(meme_txt):
            # Extract last few meaningful lines from stderr for a warning
            stderr_lines = (result.stderr or "").strip().splitlines()
            tail = "\n".join(stderr_lines[-5:]) if stderr_lines else "(no stderr)"
            print(
                f"[meme] WARNING: meme exited with code {result.returncode} "
                f"but produced output files. Continuing.\n"
                f"  Last stderr lines:\n{tail}"
            )
        else:
            # No output files – real failure.  Show only the tail of stderr
            # (the progress spam can be thousands of lines).
            stderr_lines = (result.stderr or "").strip().splitlines()
            tail = "\n".join(stderr_lines[-20:]) if stderr_lines else "(no stderr)"
            raise RuntimeError(
                f"meme failed (exit {result.returncode}). "
                f"Full log: {log_path}\n"
                f"Last stderr lines:\n{tail}\n"
                f"STDOUT: {(result.stdout or '')[:500]}"
            )
    print(f"[meme] Done. Output in {output_dir}")


def run_tomtom(meme_xml, jaspar_db, output_dir):
    """Run TOMTOM against a motif database.

    Parameters
    ----------
    meme_xml : str    – path to meme.xml from MEME output
    jaspar_db : str   – path to JASPAR .meme database (or None for bundled)
    output_dir : str  – TOMTOM output directory
    """
    exe = _find_executable("tomtom")
    os.makedirs(output_dir, exist_ok=True)

    if jaspar_db is None:
        # Check environment variable (set in Docker image)
        jaspar_db = os.environ.get("JASPAR_DB")

    if jaspar_db is None or not os.path.isfile(jaspar_db):
        # Try common bundled database paths inside the Docker image
        candidates = [
            "/opt/jaspar/JASPAR2024_CORE_fungi.meme",
            "/opt/meme/share/meme-*/db/motif_databases/JASPAR/JASPAR2024_CORE_fungi_non-redundant_pfms_meme.txt",
        ]
        import glob
        for pattern in candidates:
            matches = glob.glob(pattern)
            if matches and os.path.isfile(matches[0]):
                jaspar_db = matches[0]
                break

    if jaspar_db is None or not os.path.isfile(jaspar_db):
        raise FileNotFoundError(
            "No JASPAR database found. Upload a JASPAR MEME database file "
            "in the UI, or provide --jaspar-db on the CLI."
        )
    print(f"[tomtom] Using JASPAR database: {jaspar_db}")

    cmd = [exe, "-oc", output_dir, meme_xml, jaspar_db]

    print(f"[tomtom] {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Save full STDERR to a log file for debugging
    log_path = os.path.join(output_dir, "tomtom_stderr.log")
    try:
        with open(log_path, "w") as f:
            f.write(result.stderr or "")
    except OSError:
        pass

    tomtom_tsv = os.path.join(output_dir, "tomtom.tsv")
    if result.returncode != 0:
        if os.path.isfile(tomtom_tsv):
            stderr_lines = (result.stderr or "").strip().splitlines()
            tail = "\n".join(stderr_lines[-5:]) if stderr_lines else "(no stderr)"
            print(
                f"[tomtom] WARNING: tomtom exited with code {result.returncode} "
                f"but produced output files. Continuing.\n"
                f"  Last stderr lines:\n{tail}"
            )
        else:
            stderr_lines = (result.stderr or "").strip().splitlines()
            tail = "\n".join(stderr_lines[-20:]) if stderr_lines else "(no stderr)"
            raise RuntimeError(
                f"tomtom failed (exit {result.returncode}). "
                f"Full log: {log_path}\n"
                f"Last stderr lines:\n{tail}"
            )
    print(f"[tomtom] Done. Output in {output_dir}")


# --- Standalone CLI ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="MEME/TOMTOM wrapper")
    sub = ap.add_subparsers(dest="command")

    m = sub.add_parser("meme", help="Run MEME")
    m.add_argument("--fasta", required=True)
    m.add_argument("--output-dir", required=True)
    m.add_argument("--nmotifs", type=int, default=15)

    t = sub.add_parser("tomtom", help="Run TOMTOM")
    t.add_argument("--meme-xml", required=True)
    t.add_argument("--jaspar-db", default=None)
    t.add_argument("--output-dir", required=True)

    args = ap.parse_args()
    if args.command == "meme":
        run_meme(args.fasta, args.output_dir, nmotifs=args.nmotifs)
    elif args.command == "tomtom":
        run_tomtom(args.meme_xml, args.jaspar_db, args.output_dir)
    else:
        ap.print_help()
        sys.exit(1)
