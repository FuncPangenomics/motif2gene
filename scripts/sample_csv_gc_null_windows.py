#!/usr/bin/env python3
"""Sample random null sets from the model-input concatenate CSV.

Each set has 200 windows of 101 bp drawn from
DNA_phenotype_Full_Concatenate_Sequence_no_phenotype.csv, GC-matched
to the YPETHANOL top-200 input regions (+/- 2%), restricted to windows
that occur exactly once in the S288C reference (unique alignability),
and unique within a set.

This matches the model-input source of the original n=50 nulls, while
adding the GC / alignment controls requested for revision.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = Path(
    r"C:\Users\sriha\OneDrive\Documents\DIS\BIBM_2023_SHARED\DNA\model data"
    r"\DNA_phenotype_Full_Concatenate_Sequence_no_phenotype.csv"
)
REFERENCE = ROOT / "deploy" / "ncgr" / "staging" / "references" / "Yeast" / "reference.fasta"
PHENOTYPE_FASTA = ROOT / "YPETHANOL_top200_FR.fa"
OUT = ROOT / "matched_null_windows" / "csv_gc_n1000"
WINDOW = 101
GC_TOL = 0.02
MT = "ref|NC_001224|"


def gc_fraction(seq: str) -> float:
    if not seq or any(base not in "ACGT" for base in seq):
        return -1.0
    return (seq.count("G") + seq.count("C")) / len(seq)


def digest(seq: str) -> bytes:
    return hashlib.blake2s(seq.encode("ascii"), digest_size=8).digest()


def load_gc_targets(path: Path) -> list[float]:
    targets: list[float] = []
    name = None
    chunks: list[str] = []

    def finish() -> None:
        nonlocal name, chunks
        if name is None:
            return
        seq = "".join(chunks).upper()
        targets.append(gc_fraction(seq))
        name = None
        chunks = []

    for line in path.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            finish()
            name = line[1:].split()[0]
            chunks = []
        else:
            chunks.append(line)
    finish()
    if len(targets) != 200:
        raise SystemExit(f"expected 200 GC targets in {path}, found {len(targets)}")
    return targets


def load_genome(path: Path) -> dict[str, str]:
    genome: dict[str, str] = {}
    name = None
    chunks: list[str] = []
    for line in path.open(encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if name is not None:
                genome[name] = "".join(chunks).upper()
            token = line[1:].split()[0]
            name = token if token.endswith("|") else token
            if not name.endswith("|") and name.startswith("ref|"):
                parts = line[1:].split("|")
                name = f"ref|{parts[1]}|"
            chunks = []
        else:
            chunks.append(line)
    if name is not None:
        genome[name] = "".join(chunks).upper()
    return genome


def count_unique_kmers(genome: dict[str, str]) -> set[bytes]:
    counts: Counter[bytes] = Counter()
    for accession, seq in genome.items():
        if accession == MT or len(seq) < WINDOW:
            continue
        for start in range(0, len(seq) - WINDOW + 1):
            window = seq[start : start + WINDOW]
            if any(base not in "ACGT" for base in window):
                continue
            counts[digest(window)] += 1
    return {key for key, value in counts.items() if value == 1}


def load_csv_sequences(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"Genome", "Concatenated_Sequence"}.issubset(reader.fieldnames or []):
            raise SystemExit(f"bad CSV columns: {reader.fieldnames}")
        for row in reader:
            seq = (row.get("Concatenated_Sequence") or "").strip().upper()
            if len(seq) < WINDOW:
                continue
            rows.append((row["Genome"], seq))
    if not rows:
        raise SystemExit(f"no eligible rows in {path}")
    return rows


def build_pool(
    csv_rows: list[tuple[str, str]],
    unique_keys: set[bytes],
    rng: random.Random,
    windows_per_genome: int = 80,
) -> dict[int, list[tuple[str, int, str]]]:
    """GC-binned pool of CSV windows that uniquely occur in the reference."""
    pool: dict[int, list[tuple[str, int, str]]] = defaultdict(list)
    kept = 0
    for genome, seq in csv_rows:
        max_start = len(seq) - WINDOW
        if max_start < 0:
            continue
        local = 0
        attempts = 0
        while local < windows_per_genome and attempts < windows_per_genome * 40:
            attempts += 1
            start = rng.randint(0, max_start)
            window = seq[start : start + WINDOW]
            if any(base not in "ACGT" for base in window):
                continue
            if digest(window) not in unique_keys:
                continue
            gc = gc_fraction(window)
            if gc < 0:
                continue
            bucket = int(round(gc * 100))
            pool[bucket].append((genome, start, window))
            local += 1
            kept += 1
    print(f"Pool windows kept: {kept:,} across {len(pool)} GC buckets", flush=True)
    return pool


def pick_window(
    target_gc: float,
    pool: dict[int, list[tuple[str, int, str]]],
    used: set[str],
    rng: random.Random,
) -> tuple[str, int, str, float, bool]:
    center = int(round(target_gc * 100))
    for radius in range(0, int(GC_TOL * 100) + 1):
        buckets = [center] if radius == 0 else [center - radius, center + radius]
        candidates: list[tuple[str, int, str]] = []
        for bucket in buckets:
            candidates.extend(pool.get(bucket, []))
        rng.shuffle(candidates)
        for genome, start, window in candidates:
            if window in used:
                continue
            return genome, start, window, gc_fraction(window), False
    # Relaxed GC: any unique unused window
    all_items = [item for items in pool.values() for item in items]
    rng.shuffle(all_items)
    for genome, start, window in all_items:
        if window in used:
            continue
        return genome, start, window, gc_fraction(window), True
    raise RuntimeError("pool exhausted; increase windows_per_genome")


def write_fasta(path: Path, seed: int, windows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for index, window in enumerate(windows, start=1):
            handle.write(
                f">FR{index} CSV_GC_NULL|genome={window['genome']}|"
                f"pos={window['start']}|seed={seed}|gc={window['gc']:.4f}|"
                f"target_gc={window['target_gc']:.4f}|relaxed={int(window['relaxed'])}\n"
                f"{window['sequence']}\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--phenotype-fasta", type=Path, default=PHENOTYPE_FASTA)
    parser.add_argument("--n-sets", type=int, default=1000)
    parser.add_argument("--start-set", type=int, default=1)
    parser.add_argument("--out-dir", type=Path, default=OUT)
    parser.add_argument("--windows-per-genome", type=int, default=80)
    args = parser.parse_args()

    print("Loading GC targets from phenotype FASTA...", flush=True)
    targets = load_gc_targets(args.phenotype_fasta)
    print("Loading reference and unique 101-mers...", flush=True)
    genome = load_genome(REFERENCE)
    unique_keys = count_unique_kmers(genome)
    print(f"Unique reference 101-mers: {len(unique_keys):,}", flush=True)
    print("Loading model-input CSV...", flush=True)
    csv_rows = load_csv_sequences(args.input_csv)
    print(f"Eligible genomes: {len(csv_rows)}", flush=True)
    print("Building uniquely-alignable GC pool from CSV...", flush=True)
    pool = build_pool(csv_rows, unique_keys, random.Random(0), args.windows_per_genome)
    if sum(len(v) for v in pool.values()) < args.n_sets * 2:
        raise SystemExit("pool too small")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    end_set = args.start_set + args.n_sets - 1
    for set_index in range(args.start_set, end_set + 1):
        rng = random.Random(set_index)
        used: set[str] = set()
        windows = []
        relaxed = 0
        for target_gc in targets:
            genome_name, start, sequence, gc, was_relaxed = pick_window(
                target_gc, pool, used, rng
            )
            used.add(sequence)
            relaxed += int(was_relaxed)
            windows.append(
                {
                    "genome": genome_name,
                    "start": start,
                    "sequence": sequence,
                    "gc": gc,
                    "target_gc": target_gc,
                    "relaxed": was_relaxed,
                }
            )
        out = args.out_dir / f"set{set_index:04d}_seed{set_index}.fa"
        write_fasta(out, set_index, windows)
        rows.append(
            {
                "set": set_index,
                "seed": set_index,
                "regions": len(windows),
                "relaxed_matches": relaxed,
            }
        )
        if set_index == args.start_set or set_index % 50 == 0 or set_index == end_set:
            print(
                f"  set {set_index}: {len(windows)} regions, relaxed {relaxed}",
                flush=True,
            )

    summary = {
        "source_csv": str(args.input_csv),
        "gc_template_fasta": str(args.phenotype_fasta),
        "start_set": args.start_set,
        "sets": args.n_sets,
        "regions_per_set": 200,
        "window": WINDOW,
        "gc_tolerance": GC_TOL,
        "unique_in_reference": True,
        "runs": rows,
    }
    (args.out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {args.n_sets} sets ({args.start_set}-{end_set}) to {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
