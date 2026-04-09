#!/usr/bin/env python3
"""Extract alignment coordinates from SAM."""
import os
import re
import sys
import argparse


def parse_region_name(qname):
    info = {}
    parts = qname.split(' ', 1)
    if len(parts) >= 1:
        info['region_id'] = parts[0]
    if len(parts) >= 2:
        for item in parts[1].split('|'):
            if '=' in item:
                key, value = item.split('=', 1)
                info[key] = value
            else:
                info['phenotype'] = item
    return info


def calculate_end_position(start, cigar):
    if cigar == '*':
        return start
    end = int(start)
    for length, op in re.findall(r'(\d+)([MIDNSHPX=])', cigar):
        if op in 'MDN=X':
            end += int(length)
    return end - 1


def run(sam_file, output_file):
    """Extract coordinates from SAM.  Returns True on success."""
    if not os.path.exists(sam_file):
        print(f"Error: SAM file {sam_file} not found!")
        return False
    coordinates = []
    with open(sam_file, 'r') as f:
        for line in f:
            if line.startswith('@'):
                continue
            fields = line.strip().split('\t')
            if len(fields) < 11:
                continue
            qname, flag, rname, pos, mapq, cigar = (
                fields[0], int(fields[1]), fields[2], fields[3], fields[4], fields[5]
            )
            if rname == '*' or pos == '0':
                continue
            strand = '-' if (flag & 0x10) else '+'
            region_info = parse_region_name(qname)
            coordinates.append({
                'region_id': region_info.get('region_id', qname),
                'phenotype': region_info.get('phenotype', ''),
                'original_pos': region_info.get('pos', ''),
                'importance': region_info.get('imp', ''),
                'center': region_info.get('center', ''),
                'chromosome': rname,
                'start': pos,
                'end': calculate_end_position(int(pos), cigar),
                'strand': strand,
                'mapq': mapq,
                'cigar': cigar,
                'sequence_length': len(fields[9]),
            })
    os.makedirs(os.path.dirname(output_file) or '.', exist_ok=True)
    with open(output_file, 'w') as f:
        f.write("Region_ID\tPhenotype\tOriginal_Pos\tImportance\tCenter\t"
                "Chromosome\tStart\tEnd\tStrand\tMAPQ\tCIGAR\tSeq_Length\n")
        for c in coordinates:
            f.write(
                f"{c['region_id']}\t{c['phenotype']}\t{c['original_pos']}\t"
                f"{c['importance']}\t{c['center']}\t{c['chromosome']}\t"
                f"{c['start']}\t{c['end']}\t{c['strand']}\t{c['mapq']}\t"
                f"{c['cigar']}\t{c['sequence_length']}\n"
            )
    print(f"Extracted {len(coordinates)} coordinates to {output_file}")
    return True


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Extract coordinates from SAM")
    ap.add_argument("--sam", required=True, help="Input SAM file")
    ap.add_argument("--output", required=True, help="Output TSV file")
    args = ap.parse_args()
    ok = run(args.sam, args.output)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main() or 0)
