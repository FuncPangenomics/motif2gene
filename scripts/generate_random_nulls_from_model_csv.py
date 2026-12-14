#!/usr/bin/env python3
"""Generate phenotype-independent random-region null FASTAs from model-input DNA."""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

DEFAULT_SEEDS = [42, 137, 256, 999, 2026]


def build_seeds(total: int) -> list[int]:
    """Keep the five historical seeds, then add distinct positive integers."""
    seeds = list(DEFAULT_SEEDS)
    candidate = 1
    while len(seeds) < total:
        if candidate not in seeds:
            seeds.append(candidate)
        candidate += 1
    return seeds[:total]


def count_eligible_rows(csv_path: Path, length: int) -> int:
    """Count rows long enough to supply a window; some CSV rows are empty."""
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = sum(
            1
            for row in reader
            if len((row.get("Concatenated_Sequence") or "").strip()) >= length
        )
    if rows <= 0:
        raise ValueError(f"No eligible genome rows found in {csv_path}")
    return rows


def valid_window(sequence: str, rng: random.Random, length: int) -> tuple[int, str]:
    if len(sequence) < length:
        raise ValueError(f"Sequence has only {len(sequence)} bases; need {length}")
    max_start = len(sequence) - length
    for _ in range(1000):
        start = rng.randint(0, max_start)
        window = sequence[start : start + length].upper()
        if set(window) <= {"A", "C", "G", "T"}:
            return start, window
    raise ValueError("Could not find an A/C/G/T-only window after 1000 attempts")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-csv", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--sets", type=int, default=100)
    parser.add_argument("--regions", type=int, default=200)
    parser.add_argument("--length", type=int, default=101)
    args = parser.parse_args()

    row_count = count_eligible_rows(args.input_csv, args.length)
    seeds = build_seeds(args.sets)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Preselect genome rows independently for every set. Mapping requests to rows
    # lets us scan the 1.2-GB CSV only once while keeping each set reproducible.
    requests: dict[int, list[tuple[int, int]]] = defaultdict(list)
    rngs: dict[int, random.Random] = {}
    for seed in seeds:
        rng = random.Random(seed)
        rngs[seed] = rng
        for region_index in range(1, args.regions + 1):
            row_index = rng.randrange(row_count)
            requests[row_index].append((seed, region_index))

    records: dict[int, list[tuple[int, str, int, str]]] = {
        seed: [] for seed in seeds
    }
    with args.input_csv.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        expected = {"Genome", "Concatenated_Sequence"}
        if not expected.issubset(reader.fieldnames or []):
            raise ValueError(f"Expected columns {sorted(expected)}; got {reader.fieldnames}")
        eligible_index = 0
        for row in reader:
            sequence = (row["Concatenated_Sequence"] or "").strip()
            if len(sequence) < args.length:
                continue
            if eligible_index not in requests:
                eligible_index += 1
                continue
            genome = row["Genome"]
            for seed, region_index in requests[eligible_index]:
                start, window = valid_window(sequence, rngs[seed], args.length)
                records[seed].append((region_index, genome, start, window))
            eligible_index += 1

    for seed in seeds:
        rows = sorted(records[seed])
        if len(rows) != args.regions:
            raise RuntimeError(
                f"Seed {seed}: generated {len(rows)} records, expected {args.regions}"
            )
        output = args.out_dir / f"random200_seed{seed}.fa"
        with output.open("w", encoding="utf-8", newline="\n") as handle:
            for region_index, genome, start, window in rows:
                handle.write(
                    f">FR{region_index} RANDOM_NULL|genome={genome}|"
                    f"pos={start}|seed={seed}|len={args.length}\n{window}\n"
                )

    metadata = {
        "source": str(args.input_csv),
        "phenotype_fasta_used": False,
        "sets": args.sets,
        "regions_per_set": args.regions,
        "window_length": args.length,
        "source_genomes": row_count,
        "seeds": seeds,
        "sampling": "random genome row and random A/C/G/T-only window; with replacement",
    }
    (args.out_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    print(
        f"Generated {args.sets} FASTAs x {args.regions} regions from "
        f"{row_count} model-input genomes in {args.out_dir}"
    )


if __name__ == "__main__":
    main()
