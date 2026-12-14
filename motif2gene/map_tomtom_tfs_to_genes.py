#!/usr/bin/env python3
"""Map TOMTOM TFs to genes. Writes TF Gene Mapping Report."""
import os
import re
import sys
import argparse
from collections import defaultdict


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_tomtom_tsv(tomtom_file):
    motif_consensus_to_tfs = defaultdict(list)
    if not os.path.exists(tomtom_file):
        return motif_consensus_to_tfs
    with open(tomtom_file, 'r') as f:
        header = f.readline()
        if not header.startswith('Query_ID'):
            return motif_consensus_to_tfs
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 6:
                continue
            motif_consensus_to_tfs[fields[0]].append({
                'target_id': fields[1],
                'p_value': float(fields[3]),
                'e_value': float(fields[4]),
                'q_value': float(fields[5]),
            })
    return motif_consensus_to_tfs


def parse_meme_txt(meme_file):
    motif_id_to_consensus = {}
    with open(meme_file, 'r') as f:
        content = f.read()
    for m in re.finditer(r'MOTIF\s+(\S+)\s+(MEME-\d+)', content):
        motif_id_to_consensus[m.group(2)] = m.group(1)
    return motif_id_to_consensus


def parse_meme_motif_to_regions(meme_file, fix_region_counts=True):
    """Parse MEME output to get motif_id -> region IDs.

    fix_region_counts=True (default): each region counted once per motif, and the
    final "SUMMARY OF MOTIFS" section is not credited to the last motif.
    fix_region_counts=False keeps the original paper-era behaviour (counts 3x
    inflated, last motif over-credited). See CHANGELOG.md.
    """
    motif_to_regions = defaultdict(list)
    current_motif = None
    if not os.path.exists(meme_file):
        return motif_to_regions
    with open(meme_file, 'r') as f:
        for line in f:
            if line.startswith('MOTIF'):
                parts = line.strip().split()
                for p in parts:
                    if p.startswith('MEME-'):
                        current_motif = p
                        break
                continue
            if fix_region_counts and line.startswith('SUMMARY OF MOTIFS'):
                current_motif = None
            if current_motif and line.strip().startswith('FR'):
                fr_match = re.search(r'FR(\d+)', line)
                if fr_match:
                    fr_id = f"FR{fr_match.group(1)}"
                    if not fix_region_counts or fr_id not in motif_to_regions[current_motif]:
                        motif_to_regions[current_motif].append(fr_id)
    return motif_to_regions


def parse_nearest_genes_bed(genes_bed):
    """Parse nearest genes BED -> region_id : gene_name."""
    region_to_gene = {}
    if not os.path.exists(genes_bed):
        return region_to_gene
    with open(genes_bed, 'r') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 10:
                continue
            region_to_gene[fields[3]] = fields[9] if fields[9] != '.' else None
    return region_to_gene


def build_motif_to_genes_from_meme_and_bed(meme_file, genes_bed, alt_genes=None, fix_region_counts=True):
    """motif -> gene -> region count. alt_genes ({region: [genes]}) adds genes found
    at other near-identical genome locations of a region."""
    motif_to_regions = parse_meme_motif_to_regions(meme_file, fix_region_counts=fix_region_counts)
    region_to_gene = parse_nearest_genes_bed(genes_bed)
    motif_to_genes = defaultdict(lambda: defaultdict(int))
    for motif_id, regions in motif_to_regions.items():
        for region in regions:
            gene = region_to_gene.get(region)
            if gene:
                motif_to_genes[motif_id][gene] += 1
            for alt_gene in (alt_genes or {}).get(region, []):
                motif_to_genes[motif_id][alt_gene] += 1
    return motif_to_genes


def parse_integrated_report(integrated_report):
    motif_to_genes = defaultdict(lambda: defaultdict(int))
    current_motif = None
    with open(integrated_report, 'r', encoding='utf-8') as f:
        for line in f:
            motif_match = re.match(r'^(MEME-\d+):\s+(\S+)', line.strip())
            if motif_match:
                current_motif = motif_match.group(1)
                continue
            if current_motif:
                stripped = line.strip()
                # Generic: parse "- GENE_NAME: N region(s)" lines
                if stripped.startswith('-'):
                    gene_line_m = re.match(r'^-\s+(\S+)\s*:\s*(\d+)\s+region', stripped)
                    if gene_line_m:
                        gene = gene_line_m.group(1)
                        count = int(gene_line_m.group(2))
                        motif_to_genes[current_motif][gene] = count
    return motif_to_genes


def get_tf_name(tf_id):
    """Return TF display name. Uses the TF ID itself (no hardcoded mapping)."""
    return f"TF_{tf_id}"


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def create_tf_gene_mapping_report(tomtom_file, meme_file, integrated_report,
                                  output_file, genes_bed=None, alt_genes=None,
                                  fix_region_counts=True):
    motif_consensus_to_tfs = parse_tomtom_tsv(tomtom_file)
    all_consensus = parse_meme_txt(meme_file)

    if genes_bed and os.path.exists(genes_bed):
        motif_to_genes = build_motif_to_genes_from_meme_and_bed(
            meme_file, genes_bed, alt_genes=alt_genes, fix_region_counts=fix_region_counts)
    else:
        motif_to_genes = parse_integrated_report(integrated_report)

    tf_to_motifs_to_genes = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for consensus, tfs in motif_consensus_to_tfs.items():
        motif_id = next((mid for mid, c in all_consensus.items() if c == consensus), None)
        if not motif_id:
            continue
        genes_for_motif = motif_to_genes.get(motif_id, {})
        for tf_info in tfs:
            tf_id = tf_info['target_id']
            for gene, count in genes_for_motif.items():
                tf_to_motifs_to_genes[tf_id][motif_id][gene] = count

    os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("TOMTOM Transcription Factors -> Genes Mapping Report\n")
        f.write("=" * 80 + "\n\n")
        tf_sorted = sorted(
            tf_to_motifs_to_genes.items(),
            key=lambda x: sum(len(g) for g in x[1].values()),
            reverse=True,
        )
        for tf_id, motifs_data in tf_sorted:
            tf_name = get_tf_name(tf_id)
            f.write(f"\n{tf_id} ({tf_name})\n")
            f.write("-" * 80 + "\n")
            all_genes_for_tf = defaultdict(int)
            for genes in motifs_data.values():
                for gene, count in genes.items():
                    all_genes_for_tf[gene] += count
            f.write(f"  All Genes Associated with {tf_id} ({tf_name}):\n")
            for gene, count in sorted(all_genes_for_tf.items(), key=lambda x: -x[1]):
                f.write(f"    - {gene}: {count} region(s)\n")
            f.write("\n")
    print(f"TF Gene Mapping Report written: {output_file}")


# ---------------------------------------------------------------------------
# Public run() function (called by pipeline_core)
# ---------------------------------------------------------------------------

def run(tomtom_file, meme_file, integrated_report, output_file, genes_bed=None,
        strand_csv=None, legacy=False):
    """Map TFs to genes and write the mapping report.

    legacy=True reproduces the paper-era report (regions 3x inflated, primary
    genome location only). Default: regions counted once per motif and genes at
    other near-identical genome locations (strand_csv) are included.
    """
    from .strand_neighbors import alt_location_genes
    alt_genes = None if legacy else alt_location_genes(strand_csv)
    if not os.path.exists(integrated_report) and not (
        os.path.exists(meme_file) and genes_bed and os.path.exists(genes_bed)
    ):
        raise RuntimeError(
            f"Need integrated report or (meme.txt + nearest_genes BED). "
            f"Missing: {integrated_report}"
        )
    create_tf_gene_mapping_report(
        tomtom_file, meme_file, integrated_report, output_file, genes_bed=genes_bed,
        alt_genes=alt_genes, fix_region_counts=not legacy,
    )


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Map TFs to genes")
    ap.add_argument("--tomtom-tsv", required=True, help="Path to tomtom.tsv")
    ap.add_argument("--meme-txt", required=True, help="Path to meme.txt")
    ap.add_argument("--integrated-report", required=True, help="Integrated report")
    ap.add_argument("--genes-bed", default=None, help="Nearest genes BED")
    ap.add_argument("--output", required=True, help="Output report path")
    args = ap.parse_args()
    run(args.tomtom_tsv, args.meme_txt, args.integrated_report,
        args.output, genes_bed=args.genes_bed)
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
