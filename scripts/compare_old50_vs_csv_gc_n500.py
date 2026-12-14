#!/usr/bin/env python3
"""Compare old length-only null FASTAs vs new CSV+GC n500 sequences."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD_DIR = ROOT / "random_null_100_model_input"
OLD_SUMMARY = ROOT / "random_null_100_outputs_jaspar2024_nmotifs15" / "null100_summary.csv"
NEW_DIR = ROOT / "matched_null_windows" / "csv_gc_n1000"
OUT = ROOT / "matched_null_csv_gc_n500_paper_stats" / "overlap_old50_vs_new500.json"


def read_fasta_seqs(path: Path) -> list[str]:
    seqs: list[str] = []
    chunks: list[str] = []
    for line in path.open(encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if chunks:
                seqs.append("".join(chunks).upper())
            chunks = []
        else:
            chunks.append(line)
    if chunks:
        seqs.append("".join(chunks).upper())
    return seqs


def old_seeds_from_summary() -> list[int]:
    seeds = []
    for line in OLD_SUMMARY.open(encoding="utf-8"):
        if line.startswith("run,"):
            continue
        m = re.search(r"random200_seed(\d+)_", line)
        if m:
            seeds.append(int(m.group(1)))
    return sorted(set(seeds))


def main() -> None:
    old_seeds = old_seeds_from_summary()
    print(f"Old completed null seeds in summary: {len(old_seeds)}")

    old_by_seed: dict[int, set[str]] = {}
    old_all: set[str] = set()
    old_set_fingerprints: dict[int, frozenset[str]] = {}
    missing_old = []
    for seed in old_seeds:
        path = OLD_DIR / f"random200_seed{seed}.fa"
        if not path.is_file():
            missing_old.append(seed)
            continue
        seqs = read_fasta_seqs(path)
        old_by_seed[seed] = set(seqs)
        old_all.update(seqs)
        old_set_fingerprints[seed] = frozenset(seqs)
    print(f"Old FASTAs loaded: {len(old_by_seed)}; unique sequences: {len(old_all)}; missing: {missing_old}")

    new_all: set[str] = set()
    new_by_set: dict[int, set[str]] = {}
    identical_sets = []
    seq_hits_by_new_set = {}
    seq_hits_detail = []  # (new_set, old_seed, n_shared, shared_examples)

    for set_index in range(1, 501):
        path = NEW_DIR / f"set{set_index:04d}_seed{set_index}.fa"
        seqs = read_fasta_seqs(path)
        sset = set(seqs)
        new_by_set[set_index] = sset
        new_all.update(sset)
        shared_all = sset & old_all
        if shared_all:
            seq_hits_by_new_set[set_index] = len(shared_all)
            for old_seed, old_seqs in old_by_seed.items():
                shared = sset & old_seqs
                if shared:
                    seq_hits_detail.append(
                        {
                            "new_set": set_index,
                            "old_seed": old_seed,
                            "n_shared_seqs": len(shared),
                            "examples": sorted(shared)[:3],
                        }
                    )
            for old_seed, fingerprint in old_set_fingerprints.items():
                if sset == fingerprint:
                    identical_sets.append({"new_set": set_index, "old_seed": old_seed})

    intersection = new_all & old_all
    # which old seeds contribute to the intersection
    old_seeds_with_hit = sorted(
        seed for seed, seqs in old_by_seed.items() if seqs & new_all
    )
    new_sets_with_hit = sorted(seq_hits_by_new_set)

    report = {
        "old_null_seeds_compared": old_seeds,
        "n_old_sets": len(old_by_seed),
        "n_new_sets": 500,
        "old_unique_sequences": len(old_all),
        "new_unique_sequences": len(new_all),
        "shared_unique_sequences": len(intersection),
        "fraction_of_old_seqs_reused": round(len(intersection) / max(1, len(old_all)), 6),
        "fraction_of_new_seqs_from_old": round(len(intersection) / max(1, len(new_all)), 6),
        "identical_full_sets": identical_sets,
        "n_new_sets_with_any_shared_seq": len(new_sets_with_hit),
        "n_old_sets_with_any_shared_seq": len(old_seeds_with_hit),
        "old_seeds_with_any_shared_seq": old_seeds_with_hit,
        "new_sets_with_any_shared_seq": new_sets_with_hit[:50],
        "new_sets_with_any_shared_seq_truncated": len(new_sets_with_hit) > 50,
        "top_set_pair_overlaps": sorted(
            seq_hits_detail, key=lambda r: (-r["n_shared_seqs"], r["new_set"], r["old_seed"])
        )[:20],
        "max_shared_seqs_in_one_set_pair": max((r["n_shared_seqs"] for r in seq_hits_detail), default=0),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in report if k not in {"new_sets_with_any_shared_seq", "top_set_pair_overlaps", "old_null_seeds_compared"}}, indent=2))
    print("max shared in one pair:", report["max_shared_seqs_in_one_set_pair"])
    print("identical full sets:", identical_sets)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
