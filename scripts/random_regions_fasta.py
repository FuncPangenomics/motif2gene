#!/usr/bin/env python3
"""
Build null / random-region FASTA files for pipeline comparison against model top-k regions.

1. Concatenates all sequences from sorted *.fa files in the FRs directory (default: every .fa in the folder).
2. Draws n random windows of the same length as sequences in the model FASTA (default: YPETHANOL_top200_FR.fa).
3. Writes one FASTA per seed for reproducible replicates.

Example:
  python scripts/random_regions_fasta.py \\
    --frs-dir "C:/Users/sriha/OneDrive/Documents/DIS/BIBM_2023_SHARED/DNA/FRs/FRs" \\
    --model-fasta YPETHANOL_top200_FR.fa \\
    --out-dir random_baseline \\
    --seeds 42,137,256,999,2026
"""

from __future__ import annotations

import argparse
import glob
import os
import random
import re
from collections import Counter


def parse_fasta(path: str) -> list[tuple[str, str]]:
    """Return list of (header_line_without_gt, sequence) for records in file."""
    records: list[tuple[str, str]] = []
    header = None
    seq_chunks: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header is not None:
                    records.append((header, "".join(seq_chunks).upper()))
                header = line[1:].strip()
                seq_chunks = []
            else:
                seq_chunks.append(line)
        if header is not None:
            records.append((header, "".join(seq_chunks).upper()))
    return records


def load_concat_genome(paths: list[str]) -> str:
    """Concatenate all sequences from all FASTA files in order."""
    parts: list[str] = []
    for p in paths:
        for _, seq in parse_fasta(p):
            parts.append(seq)
    return "".join(parts)


def region_lengths_from_model(path: str) -> list[int]:
    """Return length of each non-ambiguous sequence in model FASTA (one per region)."""
    lens = []
    for _, seq in parse_fasta(path):
        seq = re.sub(r"[^ACGTacgt]", "", seq)
        lens.append(len(seq))
    return lens


def main() -> None:
    ap = argparse.ArgumentParser(description="Random region FASTA for Motif2Gene null comparison")
    ap.add_argument(
        "--frs-dir",
        default=r"C:\Users\sriha\OneDrive\Documents\DIS\BIBM_2023_SHARED\DNA\FRs\FRs",
        help="Directory containing FASTA files to concatenate",
    )
    ap.add_argument(
        "--pattern",
        default="*.fa",
        help="Glob under --frs-dir (default: all .fa files; use e.g. Y*.fa to restrict)",
    )
    ap.add_argument(
        "--model-fasta",
        default="YPETHANOL_top200_FR.fa",
        help="Model important-regions FASTA (used to infer length and count)",
    )
    ap.add_argument(
        "--n",
        type=int,
        default=None,
        help="Number of random regions (default: number of records in model FASTA)",
    )
    ap.add_argument(
        "--length",
        type=int,
        default=None,
        help="Fixed length per region (default: mode length from model FASTA)",
    )
    ap.add_argument(
        "--prefix",
        default="YPETHANOL_top200_FR",
        help="Prefix for output filenames and FASTA headers",
    )
    ap.add_argument(
        "--out-dir",
        default="random_baseline",
        help="Output directory (created if missing)",
    )
    ap.add_argument(
        "--seeds",
        default="42,137,256,999,2026",
        help="Comma-separated RNG seeds (one output file per seed)",
    )
    args = ap.parse_args()

    model_path = args.model_fasta
    if not os.path.isfile(model_path):
        raise SystemExit(f"Model FASTA not found: {model_path}")

    lens = region_lengths_from_model(model_path)
    n = args.n if args.n is not None else len(lens)
    if not lens:
        raise SystemExit("No sequences in model FASTA")
    cnt = Counter(lens)
    mode_len = cnt.most_common(1)[0][0]
    window = args.length if args.length is not None else mode_len
    if len(set(lens)) > 1:
        print(
            f"[note] Model region lengths vary: {dict(cnt)}. Using window length {window} "
            f"(mode={mode_len}).",
            file=__import__("sys").stderr,
        )

    frs = sorted(glob.glob(os.path.join(args.frs_dir, args.pattern)))
    if not frs:
        raise SystemExit(f"No files matching {args.pattern!r} under {args.frs_dir}")
    print(f"[info] Loading {len(frs)} FASTA files ({args.pattern}) from {args.frs_dir} ...")
    genome = load_concat_genome(frs)
    g = len(genome)
    print(f"[info] Concatenated genome length: {g:,} bp")
    if g < window:
        raise SystemExit("Genome shorter than window length")
    max_start = g - window
    if max_start < 0:
        raise SystemExit("Invalid window")

    os.makedirs(args.out_dir, exist_ok=True)
    seeds = [int(x.strip()) for x in args.seeds.split(",") if x.strip()]

    for seed in seeds:
        rng = random.Random(seed)
        positions = [rng.randint(0, max_start) for _ in range(n)]
        out_name = f"{args.prefix}_random{n}_seed{seed}.fa"
        out_path = os.path.join(args.out_dir, out_name)
        with open(out_path, "w", encoding="utf-8") as out:
            for i, pos in enumerate(positions, start=1):
                chunk = genome[pos : pos + window]
                # Match style: >FRn PREFIX|pos=...|seed=...
                hdr = f">FR{i} {args.prefix}_RANDOM|pos={pos}|seed={seed}|len={window}"
                out.write(hdr + "\n")
                out.write(chunk + "\n")
        print(f"[ok] Wrote {out_path} ({n} regions x {window} bp)")

    meta_path = os.path.join(args.out_dir, "README_random_baseline.txt")
    with open(meta_path, "w", encoding="utf-8") as m:
        m.write(
            "Random baseline FASTA for comparison to model-prioritized regions.\n\n"
            f"Source genome: {args.frs_dir} (sorted {args.pattern}, concatenated)\n"
            f"Model reference (length/count): {model_path}\n"
            f"Regions: {n}\n"
            f"Window length: {window} bp\n"
            f"Seeds: {seeds}\n"
            "Each file is independent draws with replacement (positions may overlap).\n"
        )
    print(f"[ok] Wrote {meta_path}")


if __name__ == "__main__":
    main()
