#!/usr/bin/env python3
"""Convert SAM alignment files to BED format."""
import os
import re
import sys
import argparse


def parse_cigar(cigar):
    if cigar == '*':
        return (0, 0)
    ref_length = query_length = 0
    for length, op in re.findall(r'(\d+)([MIDNSHPX=])', cigar):
        length = int(length)
        if op in 'MDN=X':
            ref_length += length
        if op in 'MIS=X':
            query_length += length
    return (ref_length, query_length)


def parse_region_name(qname):
    info = {}
    parts = qname.split(' ', 1)
    if len(parts) >= 1:
        info['region_id'] = parts[0]
    if len(parts) >= 2:
        metadata = parts[1]
        for item in metadata.split('|'):
            if '=' in item:
                key, value = item.split('=', 1)
                info[key] = value
            else:
                info['phenotype'] = item
    return info


def sam_to_bed(sam_file, bed_file, include_metadata=True):
    """Convert SAM to BED.  Returns True on success, False on failure."""
    if not os.path.exists(sam_file):
        print(f"Error: SAM file {sam_file} not found!")
        return False
    bed_entries = []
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
            start_0based = int(pos) - 1
            ref_length, query_length = parse_cigar(cigar)
            end_0based = start_0based + ref_length
            strand = '-' if (flag & 0x10) else '+'
            region_info = parse_region_name(qname)
            region_id = region_info.get('region_id', qname)
            if include_metadata:
                bed_entry = [
                    rname, str(start_0based), str(end_0based), region_id, mapq, strand,
                    region_info.get('phenotype', ''), region_info.get('pos', ''),
                    region_info.get('imp', ''), region_info.get('center', ''),
                    str(query_length), cigar,
                ]
            else:
                bed_entry = [rname, str(start_0based), str(end_0based), region_id, mapq, strand]
            bed_entries.append(bed_entry)
    os.makedirs(os.path.dirname(bed_file) or '.', exist_ok=True)
    header = (
        "#chrom\tchromStart\tchromEnd\tname\tscore\tstrand\tphenotype\t"
        "originalPos\timportance\tcenter\tqueryLength\tcigar\n"
        if include_metadata
        else "#chrom\tchromStart\tchromEnd\tname\tscore\tstrand\n"
    )
    with open(bed_file, 'w') as f:
        f.write(header)
        for entry in bed_entries:
            f.write('\t'.join(entry) + '\n')
    print(f"Converted {len(bed_entries)} alignments from {sam_file} to {bed_file}")
    return True


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Convert SAM to BED")
    ap.add_argument("--sam", required=True, help="Input SAM file")
    ap.add_argument("--bed", required=True, help="Output BED file")
    args = ap.parse_args()
    ok = sam_to_bed(args.sam, args.bed, include_metadata=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main() or 0)
