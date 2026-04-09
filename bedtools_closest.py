#!/usr/bin/env python3
"""Python bedtools closest: nearest gene per region. Fully configurable."""
import os
import sys
import argparse
from collections import defaultdict


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_bed_file(bed_file):
    intervals = []
    if not os.path.exists(bed_file):
        return None
    with open(bed_file, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 3:
                continue
            intervals.append({
                'chrom': fields[0],
                'start': int(fields[1]),
                'end': int(fields[2]),
                'name': fields[3] if len(fields) > 3 else f"feature_{line_num}",
                'score': fields[4] if len(fields) > 4 else '0',
                'strand': fields[5] if len(fields) > 5 else '.',
            })
    return intervals


def filter_genes_only(intervals, gene_name_start="", gene_name_min_length=0,
                      gene_name_contains_any=None, gene_filter_keywords=None):
    """Filter intervals to keep only gene-like features.

    When organism-specific filters are blank / empty the function is
    *lenient* and keeps every feature that looks like a gene (any named
    interval).  Supplying specific values narrows the filter.
    """
    if gene_name_contains_any is None:
        gene_name_contains_any = []
    if gene_filter_keywords is None:
        gene_filter_keywords = []

    # If no organism-specific filtering configured, return all named intervals
    no_filter = (not gene_name_start and not gene_name_contains_any
                 and not gene_filter_keywords)

    genes = []
    for iv in intervals:
        name = iv['name']
        if not name or name.startswith("#"):
            continue

        if no_filter:
            # Accept everything
            genes.append(iv)
            continue

        # Apply organism-specific filter
        if gene_name_start and not name.startswith(gene_name_start):
            continue
        if gene_name_min_length and len(name) <= gene_name_min_length:
            continue
        if gene_name_contains_any:
            has_marker = any(x in name for x in gene_name_contains_any)
            if not has_marker:
                continue
        if gene_filter_keywords:
            excluded = any(kw in name.lower() for kw in gene_filter_keywords)
            if excluded:
                continue
        genes.append(iv)
    return genes


# ---------------------------------------------------------------------------
# Distance / closest
# ---------------------------------------------------------------------------

def calc_dist(region, gene):
    if region['end'] > gene['start'] and region['start'] < gene['end']:
        return 0, True
    if region['end'] <= gene['start']:
        return gene['start'] - region['end'], False
    return region['start'] - gene['end'], False


def find_closest_genes(query_intervals, reference_intervals, chrom_mapping):
    for r in reference_intervals:
        r['chrom_mapped'] = chrom_mapping.get(r['chrom'], r['chrom'])
    for q in query_intervals:
        q['chrom_mapped'] = chrom_mapping.get(q['chrom'], q['chrom'])
    ref_by_chrom = defaultdict(list)
    for r in reference_intervals:
        ref_by_chrom[r['chrom_mapped']].append(r)
    results = []
    for query in query_intervals:
        qc = query['chrom_mapped']
        closest_gene, min_dist, best_overlap = None, float('inf'), False
        for gene in ref_by_chrom.get(qc, []):
            dist, overlap = calc_dist(query, gene)
            if overlap:
                if not best_overlap or dist < min_dist:
                    closest_gene, min_dist, best_overlap = gene, dist, True
            elif not best_overlap and dist < min_dist:
                closest_gene, min_dist, best_overlap = gene, dist, False
        if closest_gene:
            dist, overlap = calc_dist(query, closest_gene)
            results.append({
                'query': query, 'closest_gene': closest_gene,
                'distance': dist, 'overlap': overlap,
            })
        else:
            results.append({
                'query': query, 'closest_gene': None,
                'distance': None, 'overlap': False,
            })
    return results


# ---------------------------------------------------------------------------
# Public run() function (called by pipeline_core)
# ---------------------------------------------------------------------------

def run(query_bed, reference_bed, output_file,
        chrom_mapping=None, gene_name_start="Y", gene_name_min_length=4,
        gene_name_contains_any=None, gene_filter_keywords=None):
    """Find nearest gene per region. Writes output BED file."""
    if chrom_mapping is None:
        chrom_mapping = {}

    print("Finding nearest genes...")
    query_intervals = parse_bed_file(query_bed)
    if query_intervals is None:
        raise FileNotFoundError(f"Query BED not found: {query_bed}")
    ref_intervals = parse_bed_file(reference_bed)
    if ref_intervals is None:
        raise FileNotFoundError(f"Reference BED not found: {reference_bed}")

    genes = filter_genes_only(
        ref_intervals,
        gene_name_start=gene_name_start,
        gene_name_min_length=gene_name_min_length,
        gene_name_contains_any=gene_name_contains_any,
        gene_filter_keywords=gene_filter_keywords,
    )
    results = find_closest_genes(query_intervals, genes, chrom_mapping)

    os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
    with open(output_file, 'w') as f:
        f.write("#Query_chrom\tQuery_start\tQuery_end\tQuery_name\tQuery_score\t"
                "Query_strand\tGene_chrom\tGene_start\tGene_end\tGene_name\t"
                "Gene_score\tGene_strand\tDistance\tOverlap\n")
        for r in results:
            q, g = r['query'], r['closest_gene']
            if g:
                f.write(
                    f"{q['chrom']}\t{q['start']}\t{q['end']}\t{q['name']}\t"
                    f"{q['score']}\t{q['strand']}\t{g['chrom']}\t{g['start']}\t"
                    f"{g['end']}\t{g['name']}\t{g['score']}\t{g['strand']}\t"
                    f"{r['distance']}\t{'Yes' if r['overlap'] else 'No'}\n"
                )
            else:
                f.write(
                    f"{q['chrom']}\t{q['start']}\t{q['end']}\t{q['name']}\t"
                    f"{q['score']}\t{q['strand']}\t.\t.\t.\t.\t.\t.\t.\tNo\n"
                )
    matched = sum(1 for r in results if r['closest_gene'])
    print(f"Written {output_file}; regions with gene: {matched}")


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Find nearest gene per region")
    ap.add_argument("--query-bed", required=True, help="Query BED file")
    ap.add_argument("--reference-bed", required=True, help="Reference annotations BED")
    ap.add_argument("--output", required=True, help="Output BED file")
    args = ap.parse_args()
    run(args.query_bed, args.reference_bed, args.output)
    return 0


if __name__ == '__main__':
    sys.exit(main())
