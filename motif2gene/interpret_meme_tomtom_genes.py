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

def parse_meme_txt(meme_file, fix_region_counts=True):
    """Parse meme.txt into motifs and motif -> region list.

    fix_region_counts=True (default) fixes two counting problems:
      1. meme.txt lists every region's FR line three times per motif; each region
         is now counted once per motif.
      2. The final "SUMMARY OF MOTIFS / Combined block diagrams" section lists all
         regions and was credited to the LAST motif; parsing now stops there.
    fix_region_counts=False keeps the original behaviour used for the published
    paper-era reports; see CHANGELOG.md.
    """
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
        if fix_region_counts and line.startswith('SUMMARY OF MOTIFS'):
            current_motif = None  # the summary lists every region; do not credit it to the last motif
        if current_motif and line.strip().startswith('FR'):
            fr_match = re.search(r'FR(\d+)', line)
            if fr_match:
                fr_id = f"FR{fr_match.group(1)}"
                if not fix_region_counts or fr_id not in motif_to_regions[current_motif]:
                    motif_to_regions[current_motif].append(fr_id)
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
                             region_to_gene, output_file, phenotype, alt_genes=None):
    """Write the integrated text report.

    alt_genes: optional {region: [gene, ...]} for other genome locations of a
    region (from strand_neighbors.csv). When given, those genes are counted too
    and a column lists them. None = primary location only (paper-compatible).
    """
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
                for alt_gene in (alt_genes or {}).get(region, []):
                    genes_found[alt_gene] += 1
            if genes_found:
                for gene, count in sorted(genes_found.items(), key=lambda x: -x[1])[:10]:
                    f.write(f"    - {gene}: {count} region(s)\n")
        f.write("\n\nREGION-BY-REGION SUMMARY\n")
        f.write("=" * 80 + "\n\n")
        region_to_motifs = defaultdict(list)
        for mid, regs in motif_to_regions.items():
            for r in regs:
                region_to_motifs[r].append(mid)
        alt_col = "\tAlt_Location_Genes" if alt_genes is not None else ""
        f.write(f"Region\tNearest_Gene\tOverlap\tDistance\tMotifs_Found{alt_col}\n")
        for region in sorted(
            region_to_gene.keys(),
            key=lambda x: int(re.search(r'\d+', x).group()) if re.search(r'\d+', x) else 0,
        ):
            gi = region_to_gene[region]
            f.write(
                f"{region}\t{gi.get('gene_name', 'N/A')}\t{gi.get('overlap', 'No')}\t"
                f"{gi.get('distance', 'N/A')}\t"
                f"{', '.join(region_to_motifs.get(region, [])) or 'None'}"
                + (f"\t{', '.join(alt_genes.get(region, [])) or '-'}" if alt_genes is not None else "")
                + "\n"
            )
    print(f"Integrated report written: {output_file}")


# ---------------------------------------------------------------------------
# Public run() function (called by pipeline_core)
# ---------------------------------------------------------------------------

def write_region_neighbors_report(motifs, motif_to_regions, motif_to_tfs,
                                  region_to_gene, strand_rows, csv_out):
    """One row per region: motifs, TOMTOM TFs, single nearest gene, and the
    4 strand-aware gene records (same/opposite x upstream/downstream)."""
    import csv
    from .strand_neighbors import neighbor_columns

    region_to_motifs = defaultdict(list)
    for mid, regs in motif_to_regions.items():
        for r in regs:
            if mid not in region_to_motifs[r]:
                region_to_motifs[r].append(mid)

    def _num(x):
        m = re.search(r'\d+', x)
        return int(m.group()) if m else 0

    regions = sorted(set(strand_rows) | set(region_to_gene), key=_num)
    cols = neighbor_columns()
    os.makedirs(os.path.dirname(csv_out) or '.', exist_ok=True)
    with open(csv_out, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(["Region_ID", "Motifs_Found", "TOMTOM_TF_Matches",
                    "Single_Nearest_Gene", "Single_Nearest_Distance", "Single_Nearest_Overlap"]
                   + cols)
        for region in regions:
            mids = sorted(region_to_motifs.get(region, []), key=get_motif_num)
            tfs = []
            for mid in mids:
                consensus = motifs.get(mid, {}).get('consensus')
                for tf in motif_to_tfs.get(consensus, []):
                    if tf['target_id'] not in tfs:
                        tfs.append(tf['target_id'])
            gi = region_to_gene.get(region, {})
            # One row per genome location; the original single-nearest columns
            # describe the primary location only.
            for srow in strand_rows.get(region) or [{}]:
                primary = srow.get("Is_Primary", "Yes") == "Yes"
                w.writerow([
                    region,
                    ", ".join(mids),
                    ", ".join(tfs),
                    (gi.get('gene_name') or "") if primary else "",
                    (gi.get('distance') or "") if primary else "",
                    (gi.get('overlap') or "") if primary else "",
                ] + [srow.get(c, "") for c in cols])
    n_rows = sum(len(v) for v in strand_rows.values())
    print(
        f"Region strand-neighbors report written: {csv_out} "
        f"({len(regions)} regions, {n_rows} location rows)"
    )


def run(meme_file, tomtom_file, genes_file, output_file, phenotype="analysis",
        strand_csv=None, region_report_csv=None, legacy=False):
    """Integrate MEME + TOMTOM + nearest genes.

    legacy=True reproduces the published paper-era integrated report: regions
    are not de-duplicated per motif (counts 3x) and only the primary genome
    location is used. Default: each region counted once per motif, and genes at
    other near-identical genome locations (strand_csv) are counted too.
    """
    from .strand_neighbors import alt_location_genes, load_by_region
    print("Integrating MEME, TOMTOM, and gene annotations..."
          + (" [paper-compatible mode]" if legacy else ""))
    motifs, motif_to_regions = parse_meme_txt(meme_file, fix_region_counts=not legacy)
    if motifs is None:
        raise RuntimeError(f"Failed to parse MEME file: {meme_file}")
    motif_to_tfs = parse_tomtom_tsv(tomtom_file)
    region_to_gene = parse_nearest_genes(genes_file)
    if region_to_gene is None:
        raise RuntimeError(f"Failed to parse nearest genes: {genes_file}")
    alt_genes = None if legacy else alt_location_genes(strand_csv)
    create_integrated_report(
        motifs, motif_to_regions, motif_to_tfs,
        region_to_gene, output_file, phenotype, alt_genes=alt_genes,
    )
    if region_report_csv:
        strand_rows = load_by_region(strand_csv)
        if strand_rows:
            write_region_neighbors_report(
                motifs, motif_to_regions, motif_to_tfs,
                region_to_gene, strand_rows, region_report_csv,
            )
        else:
            print("Strand neighbors CSV not available; skipping region strand report.")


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
