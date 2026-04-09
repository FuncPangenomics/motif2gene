#!/usr/bin/env python3
"""Convert GFF3 to BED format. Smart gene extraction by feature type."""
import os
import sys
import argparse


# GFF feature types that represent genes (column 3).
# Checked in priority order — if the GFF has "gene" rows we use those;
# otherwise we fall back to broader types.
GENE_FEATURE_TYPES = [
    "gene",
    "protein_coding_gene",
    "ncRNA_gene",
    "pseudogene",
    "transposable_element_gene",
]

FALLBACK_FEATURE_TYPES = [
    "mRNA",
    "CDS",
    "exon",
    "transcript",
]


def convert_gff_to_bed(gff_file, bed_file):
    """Convert a GFF3 file to BED format.

    Extracts gene-level features by GFF type.  If no gene-type features
    are found, falls back to mRNA/CDS/transcript.  If none of those either,
    all features are included.

    Returns True on success, False on failure.
    """
    if not os.path.exists(gff_file):
        print(f"Error: GFF file {gff_file} not found!")
        return False

    # First pass: collect all features grouped by type
    all_features = []
    feature_types_seen = set()

    with open(gff_file, 'r') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            fields = line.strip().split('\t')
            if len(fields) < 9:
                continue
            feature_type = fields[2]
            feature_types_seen.add(feature_type.lower())
            seqid = fields[0]
            start = int(fields[3]) - 1   # GFF is 1-based, BED is 0-based
            end = int(fields[4])
            score = fields[5] if fields[5] != '.' else '0'
            strand = fields[6] if fields[6] in ['+', '-'] else '.'

            attrs = {}
            for attr in fields[8].split(';'):
                if '=' in attr:
                    k, v = attr.split('=', 1)
                    attrs[k.strip()] = v.strip()

            name = attrs.get('Name', attrs.get('gene', attrs.get('ID', 'feature')))

            all_features.append({
                'type': feature_type,
                'fields': [seqid, str(start), str(end), name, score, strand],
            })

    # Decide which feature types to keep
    chosen_types = None
    for ft in GENE_FEATURE_TYPES:
        if ft.lower() in feature_types_seen:
            if chosen_types is None:
                chosen_types = set()
            chosen_types.add(ft.lower())

    if chosen_types is None:
        # No gene-type features; try fallbacks
        for ft in FALLBACK_FEATURE_TYPES:
            if ft.lower() in feature_types_seen:
                if chosen_types is None:
                    chosen_types = set()
                chosen_types.add(ft.lower())

    # Filter features
    if chosen_types:
        bed_entries = [f['fields'] for f in all_features
                       if f['type'].lower() in chosen_types]
        print(f"GFF feature types used: {', '.join(sorted(chosen_types))}  "
              f"({len(bed_entries)} features)")
    else:
        # Ultimate fallback: use everything
        bed_entries = [f['fields'] for f in all_features]
        print(f"No gene/mRNA features found in GFF — using all {len(bed_entries)} features")

    print(f"GFF feature types in file: {', '.join(sorted(feature_types_seen))}")

    os.makedirs(os.path.dirname(bed_file) or '.', exist_ok=True)
    with open(bed_file, 'w') as f:
        f.write("#chrom\tchromStart\tchromEnd\tname\tscore\tstrand\n")
        for e in bed_entries:
            f.write('\t'.join(e) + '\n')
    print(f"Converted {len(bed_entries)} features to {bed_file}")
    return True


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Convert GFF3 to BED")
    ap.add_argument("--gff", required=True, help="Input GFF file path")
    ap.add_argument("--bed", default=None, help="Output BED path (default: <gff>.bed)")
    args = ap.parse_args()
    gff_file = args.gff
    bed_file = args.bed or gff_file.replace(".gff", ".bed")
    ok = convert_gff_to_bed(gff_file, bed_file)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
