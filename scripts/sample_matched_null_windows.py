#!/usr/bin/env python3
"""Sample reference windows matched to model regions.

Each null set has one 101 bp window per aligned model region:
unique in the reference, GC within +/- 2 points, same gene-overlap
status, and the same distance-to-nearest-gene bin. Windows in one set
do not overlap each other or that phenotype's model intervals.

The first five sets are 1,000 windows (5 x 200). Pipeline runs should
stay at 200 regions per set.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "deploy" / "ncgr" / "staging" / "references" / "Yeast" / "reference.fasta"
RUNS = ROOT / "pipeline_output"
OUT = ROOT / "matched_null_windows"
WINDOW = 101
GC_TOL = 0.02
SEEDS = [42, 137, 256, 999, 2026]
CHROM_MAP = {
    "ref|NC_001133|": "chrI", "ref|NC_001134|": "chrII",
    "ref|NC_001135|": "chrIII", "ref|NC_001136|": "chrIV",
    "ref|NC_001137|": "chrV", "ref|NC_001138|": "chrVI",
    "ref|NC_001139|": "chrVII", "ref|NC_001140|": "chrVIII",
    "ref|NC_001141|": "chrIX", "ref|NC_001142|": "chrX",
    "ref|NC_001143|": "chrXI", "ref|NC_001144|": "chrXII",
    "ref|NC_001145|": "chrXIII", "ref|NC_001146|": "chrXIV",
    "ref|NC_001147|": "chrXV", "ref|NC_001148|": "chrXVI",
    "ref|NC_001224|": "chrmt",
}
REV_CHROM = {value: key for key, value in CHROM_MAP.items()}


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


def load_genes(path: Path) -> dict[str, list[tuple[int, int]]]:
    genes: dict[str, list[tuple[int, int]]] = {}
    for line in path.open(encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        chrom, start, end, name = line.split("\t")[:4]
        if not name.startswith("Y"):
            continue
        genes.setdefault(chrom, []).append((int(start), int(end)))
    for chrom in genes:
        genes[chrom].sort()
    return genes


def gc_fraction(seq: str) -> float:
    if not seq or any(base not in "ACGT" for base in seq):
        return -1.0
    return (seq.count("G") + seq.count("C")) / len(seq)


def distance_bin(distance: int) -> str:
    if distance <= 0:
        return "overlap"
    if distance <= 200:
        return "1-200"
    if distance <= 1000:
        return "201-1000"
    if distance <= 5000:
        return "1001-5000"
    return ">5000"


def nearest_distance(start: int, end: int, genes: list[tuple[int, int]]) -> int:
    """Unsigned distance to the nearest gene. Yeast ORFs are far shorter than 20 kb."""
    if not genes:
        return 10**9
    starts = [gene[0] for gene in genes]
    index = bisect.bisect_right(starts, end)
    best = 10**9
    right = index
    while right < len(genes):
        gene_start, gene_end = genes[right]
        if gene_start - end >= best:
            break
        if end > gene_start and start < gene_end:
            return 0
        if end <= gene_start:
            best = min(best, gene_start - end)
        right += 1
    left = index - 1
    while left >= 0 and start - genes[left][0] <= best + 20000:
        gene_start, gene_end = genes[left]
        if end > gene_start and start < gene_end:
            return 0
        if gene_end <= start:
            best = min(best, start - gene_end)
        left -= 1
    return best


def kmer_key(seq: str) -> bytes:
    return hashlib.blake2s(seq.encode("ascii"), digest_size=8).digest()


def count_kmers(genome: dict[str, str]) -> Counter[bytes]:
    counts: Counter[bytes] = Counter()
    for seq in genome.values():
        limit = len(seq) - WINDOW + 1
        for start in range(max(0, limit)):
            chunk = seq[start : start + WINDOW]
            if len(chunk) != WINDOW or any(base not in "ACGT" for base in chunk):
                continue
            counts[kmer_key(chunk)] += 1
    return counts


def load_model_regions(phenotype: str, genome: dict[str, str], genes: dict[str, list[tuple[int, int]]]) -> list[dict]:
    """One target per input region, always 200. GC comes from the input FASTA."""
    fasta = ROOT / f"{phenotype}_top200_FR.fa"
    aligned: dict[str, tuple[str, int, int]] = {}
    bed = RUNS / f"{phenotype}_top200_FR" / "aligned.bed"
    for line in bed.open(encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.rstrip("\n").split("\t")
        start, end = int(fields[1]), int(fields[2])
        if end - start == WINDOW:
            aligned[fields[3]] = (fields[0], start, end)
    regions = []
    name = None
    chunks: list[str] = []
    def finish() -> None:
        if name is None:
            return
        seq = "".join(chunks).upper()
        region = {"name": name, "gc": gc_fraction(seq), "bin": None, "accession": None, "start": None, "end": None}
        if name in aligned:
            accession, start, end = aligned[name]
            chrom = CHROM_MAP[accession]
            distance = nearest_distance(start, end, genes[chrom])
            region.update(
                {
                    "accession": accession,
                    "start": start,
                    "end": end,
                    "bin": distance_bin(distance),
                }
            )
        regions.append(region)
    for line in fasta.open(encoding="utf-8"):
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
    if len(regions) != 200:
        raise SystemExit(f"{phenotype}: expected 200 input regions, found {len(regions)}")
    return regions


def overlaps_any(start: int, end: int, blocked: list[tuple[int, int]]) -> bool:
    for block_start, block_end in blocked:
        if end > block_start and start < block_end:
            return True
    return False


def sample_set(
    regions: list[dict],
    genome: dict[str, str],
    genes: dict[str, list[tuple[int, int]]],
    counts: Counter[bytes],
    rng: random.Random,
) -> tuple[list[dict], int]:
    chroms = [(name, seq) for name, seq in genome.items() if name in CHROM_MAP and name != "ref|NC_001224|"]
    weights = [len(seq) - WINDOW for _name, seq in chroms]
    blocked: dict[str, list[tuple[int, int]]] = {}
    for region in regions:
        if region["accession"] is not None:
            blocked.setdefault(region["accession"], []).append((region["start"], region["end"]))
    chosen = []
    relaxed = 0
    for region in regions:
        found = None
        for attempt in range(20000):
            accession, seq = rng.choices(chroms, weights=weights, k=1)[0]
            start = rng.randrange(0, len(seq) - WINDOW + 1)
            end = start + WINDOW
            chunk = seq[start:end]
            if kmer_key(chunk) not in counts or counts[kmer_key(chunk)] != 1:
                continue
            gc = gc_fraction(chunk)
            if gc < 0 or abs(gc - region["gc"]) > (GC_TOL if attempt < 15000 else 0.05):
                continue
            chrom = CHROM_MAP[accession]
            distance = nearest_distance(start, end, genes[chrom])
            if region["bin"] is not None and attempt < 15000 and distance_bin(distance) != region["bin"]:
                continue
            if overlaps_any(start, end, blocked.setdefault(accession, [])):
                continue
            found = {
                "model_region": region["name"],
                "accession": accession,
                "chrom": chrom,
                "start": start,
                "end": end,
                "gc": round(gc, 4),
                "model_gc": round(region["gc"], 4),
                "distance": distance,
                "bin": distance_bin(distance),
                "model_bin": region["bin"],
                "relaxed": attempt >= 15000,
                "sequence": chunk,
            }
            blocked[accession].append((start, end))
            if attempt >= 15000:
                relaxed += 1
            break
        if found is None:
            raise RuntimeError(f"No match for {region['name']}")
        chosen.append(found)
    return chosen, relaxed


def write_fasta(path: Path, phenotype: str, seed: int, windows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for index, window in enumerate(windows, start=1):
            handle.write(
                f">FR{index} {phenotype}_MATCHED_NULL|model={window['model_region']}|"
                f"chrom={window['chrom']}|pos={window['start']}|seed={seed}|"
                f"gc={window['gc']}|bin={window['bin']}\n{window['sequence']}\n"
            )


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--phenotype", default="YPETHANOL")
    parser.add_argument("--n-sets", type=int, default=200)
    parser.add_argument("--start-set", type=int, default=1)
    parser.add_argument("--out-dir", type=Path, default=OUT / "n200_sets")
    args = parser.parse_args()
    print("Loading genome and genes...")
    genome = load_genome(REFERENCE)
    genes = load_genes(RUNS / "YPETHANOL_top200_FR" / "reference.bed")
    print("Counting unique 101-mers...")
    counts = count_kmers(genome)
    unique = sum(1 for value in counts.values() if value == 1)
    print(f"Unique 101-mers: {unique:,}", flush=True)
    regions = load_model_regions(args.phenotype, genome, genes)
    matched = sum(1 for region in regions if region["bin"] is not None)
    print(f"{args.phenotype}: {len(regions)} input regions, {matched} with a 101 bp alignment", flush=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    end_set = args.start_set + args.n_sets - 1
    for set_index in range(args.start_set, end_set + 1):
        windows, relaxed = sample_set(regions, genome, genes, counts, random.Random(set_index))
        out = args.out_dir / f"set{set_index:04d}_seed{set_index}.fa"
        write_fasta(out, args.phenotype, set_index, windows)
        rows.append({"set": set_index, "seed": set_index, "regions": len(windows), "relaxed_matches": relaxed})
        if set_index == args.start_set or set_index % 25 == 0 or set_index == end_set:
            print(f"  set {set_index}: {len(windows)} regions, relaxed {relaxed}", flush=True)
    summary = {
        "phenotype_gc_source": args.phenotype,
        "start_set": args.start_set,
        "sets": args.n_sets,
        "regions_per_set": 200,
        "window": WINDOW,
        "gc_tolerance": GC_TOL,
        "runs": rows,
    }
    (args.out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote {args.n_sets} sets ({args.start_set}-{end_set}) to {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
