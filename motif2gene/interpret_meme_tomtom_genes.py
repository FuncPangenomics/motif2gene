#!/usr/bin/env python3
"""Integrate MEME, TOMTOM, and nearest genes into one report."""
import os
import re
import sys
import argparse
from collections import defaultdict


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_meme_txt(meme_file):
    motifs = {}
    motif_to_regions = defaultdict(list)
    current_motif = None
    if not os.path.exists(meme_file):
        print(f"Error: MEME file {meme_file} not found!")
        return None, None
    with open(meme_file, 'r') as f:
        lines = f.readlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('MOTIF'):
            parts = line.split()
            if len(parts) >= 3:
                consensus_seq, motif_id = parts[1], parts[2]
                mw = re.search(r'width\s*=\s*(\d+)', line)
                ms = re.search(r'sites\s*=\s*(\d+)', line)
                # MEME may use scientific notation with e+ or e- (e.g. 1.8e+125)
                me = re.search(r'E-value\s*=\s*([\d.eE+\-]+)', line)
                width = int(mw.group(1)) if mw else None
                sites = int(ms.group(1)) if ms else None
                e_value = float(me.group(1)) if me else None
                motifs[motif_id] = {
                    'name': motif_id, 'consensus': consensus_seq,
                    'width': width, 'sites': sites, 'e_value': e_value,
                }
                current_motif = motif_id
        if current_motif and line.strip().startswith('FR'):
            fr_match = re.search(r'FR(\d+)', line)
            if fr_match:
                motif_to_regions[current_motif].append(f"FR{fr_match.group(1)}")
        i += 1
    return motifs, motif_to_regions


def parse_tomtom_tsv(tomtom_file):
    motif_to_tfs = defaultdict(list)
    if not os.path.exists(tomtom_file):
        return motif_to_tfs
    with open(tomtom_file, 'r') as f:
        header = f.readline()
        if not header.startswith('Query_ID'):
            return motif_to_tfs
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 6:
                continue
            motif_to_tfs[fields[0]].append({
                'target_id': fields[1],
                'p_value': float(fields[3]),
                'e_value': float(fields[4]),
                'q_value': float(fields[5]),
            })
    return motif_to_tfs


def parse_nearest_genes(genes_file):
    region_to_gene = {}
    if not os.path.exists(genes_file):
        print(f"Error: {genes_file} not found!")
        return None
    with open(genes_file, 'r') as f:
        f.readline()  # skip header
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 13:
                continue
            query_name = fields[3]
            region_to_gene[query_name] = {
                'gene_name': fields[9] if fields[9] != '.' else None,
                'gene_chrom': fields[6] if fields[6] != '.' else None,
                'gene_start': fields[7] if len(fields) > 7 and fields[7] != '.' else None,
                'gene_end': fields[8] if len(fields) > 8 and fields[8] != '.' else None,
                'distance': fields[12] if len(fields) > 12 else None,
                'overlap': fields[13] if len(fields) > 13 else 'No',
            }
    return region_to_gene


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def get_motif_num(motif_id):
    try:
        if '-' in motif_id:
            return int(motif_id.split('-')[1])
        m = re.search(r'(\d+)$', motif_id)
        return int(m.group(1)) if m else 0
    except Exception:
        return 0


def create_integrated_report(motifs, motif_to_regions, motif_to_tfs,
                             region_to_gene, output_file, phenotype):
    os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
    with open(output_file, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write(f"{phenotype} Important Regions - Integrated Analysis Report\n")
        f.write("=" * 80 + "\n\n")
        f.write("SUMMARY STATISTICS\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total motifs: {len(motifs)}\n")
        f.write(f"Total regions: {len(region_to_gene)}\n")
        f.write(f"Regions with gene: {sum(1 for v in region_to_gene.values() if v['gene_name'])}\n\n")
        f.write("MOTIF-BY-MOTIF ANALYSIS\n")
        f.write("=" * 80 + "\n\n")
        for motif_id in sorted(motifs.keys(), key=get_motif_num):
            motif = motifs[motif_id]
            regions = motif_to_regions.get(motif_id, [])
            f.write(f"\n{motif_id}: {motif['consensus']}\n")
            f.write("-" * 80 + "\n")
            f.write(f"  Consensus: {motif['consensus']}\n")
            f.write(f"  Regions containing this motif: {len(regions)}\n")
            tfs = motif_to_tfs.get(motif['consensus'], [])
            if tfs:
                for tf in sorted(tfs, key=lambda x: x['q_value'])[:5]:
                    f.write(f"    TF {tf['target_id']}: q-value={tf['q_value']:.2e}\n")
            genes_found = defaultdict(int)
            for region in regions:
                if region in region_to_gene and region_to_gene[region]['gene_name']:
                    genes_found[region_to_gene[region]['gene_name']] += 1
            if genes_found:
                for gene, count in sorted(genes_found.items(), key=lambda x: -x[1])[:10]:
                    f.write(f"    - {gene}: {count} region(s)\n")
        f.write("\n\nREGION-BY-REGION SUMMARY\n")
        f.write("=" * 80 + "\n\n")
        region_to_motifs = defaultdict(list)
        for mid, regs in motif_to_regions.items():
            for r in regs:
                region_to_motifs[r].append(mid)
        f.write("Region\tNearest_Gene\tOverlap\tDistance\tMotifs_Found\n")
        for region in sorted(
            region_to_gene.keys(),
            key=lambda x: int(re.search(r'\d+', x).group()) if re.search(r'\d+', x) else 0,
        ):
            gi = region_to_gene[region]
            f.write(
                f"{region}\t{gi.get('gene_name', 'N/A')}\t{gi.get('overlap', 'No')}\t"
                f"{gi.get('distance', 'N/A')}\t"
                f"{', '.join(region_to_motifs.get(region, [])) or 'None'}\n"
            )
    print(f"Integrated report written: {output_file}")


# ---------------------------------------------------------------------------
# Public run() function (called by pipeline_core)
# ---------------------------------------------------------------------------

def run(meme_file, tomtom_file, genes_file, output_file, phenotype="analysis"):
    """Integrate MEME + TOMTOM + nearest genes."""
    print("Integrating MEME, TOMTOM, and gene annotations...")
    motifs, motif_to_regions = parse_meme_txt(meme_file)
    if motifs is None:
        raise RuntimeError(f"Failed to parse MEME file: {meme_file}")
    motif_to_tfs = parse_tomtom_tsv(tomtom_file)
    region_to_gene = parse_nearest_genes(genes_file)
    if region_to_gene is None:
        raise RuntimeError(f"Failed to parse nearest genes: {genes_file}")
    create_integrated_report(
        motifs, motif_to_regions, motif_to_tfs,
        region_to_gene, output_file, phenotype,
    )


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Integrate MEME + TOMTOM + genes")
    ap.add_argument("--meme-txt", required=True, help="Path to meme.txt")
    ap.add_argument("--tomtom-tsv", required=True, help="Path to tomtom.tsv")
    ap.add_argument("--genes-bed", required=True, help="Nearest genes BED file")
    ap.add_argument("--output", required=True, help="Output report path")
    ap.add_argument("--name", default="analysis", help="Analysis name")
    args = ap.parse_args()
    meme_file = args.meme_txt
    if os.path.isdir(meme_file):
        meme_file = os.path.join(meme_file, "meme.txt")
    tomtom_file = args.tomtom_tsv
    if os.path.isdir(tomtom_file):
        tomtom_file = os.path.join(tomtom_file, "tomtom.tsv")
    run(meme_file, tomtom_file, args.genes_bed, args.output, args.name)
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
