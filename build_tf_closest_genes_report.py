#!/usr/bin/env python3
"""Build final CSV report: TF_ID, TF_Name, Gene, Region_Count."""
import re
import csv
import os
import sys
import argparse


def parse_report(path, tf_id_regex=None, gene_regex=None):
    """Parse the TF Gene Mapping Report and return list of tuples."""
    if not tf_id_regex:
        tf_id_regex = r"[A-Z]{2}\d+\.\d+"
    if not gene_regex:
        # Generic fallback: match any non-whitespace token as a gene name
        gene_regex = r"\S+"

    tf_genes = []
    current_tf_id = current_tf_name = None
    tf_id_pat = re.compile(rf"^({tf_id_regex})\s+\((.+)\)\s*$")
    all_genes_pat = re.compile(
        rf"^\s*All Genes Associated with\s+({tf_id_regex})\s+\((.+)\)\s*:\s*$"
    )
    gene_line_pat = re.compile(rf"^\s*-\s+({gene_regex})\s*:\s*(\d+)\s+region")

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            m = tf_id_pat.match(line.strip())
            if m:
                current_tf_id, current_tf_name = m.group(1), m.group(2).strip()
                continue
            am = all_genes_pat.match(line)
            if am:
                current_tf_id, current_tf_name = am.group(1), am.group(2).strip()
                continue
            gm = gene_line_pat.match(line)
            if gm and current_tf_id:
                tf_genes.append((
                    current_tf_id, current_tf_name,
                    gm.group(1), int(gm.group(2)),
                ))
    return tf_genes


# ---------------------------------------------------------------------------
# Public run() function (called by pipeline_core)
# ---------------------------------------------------------------------------

def run(report_path, csv_out, tf_id_regex=None, gene_regex=None):
    """Build the final CSV from the TF Gene Mapping Report."""
    if not os.path.exists(report_path):
        raise FileNotFoundError(
            f"{report_path} not found. Run map_tomtom_tfs_to_genes first."
        )
    rows = parse_report(report_path, tf_id_regex=tf_id_regex, gene_regex=gene_regex)
    rows.sort(key=lambda x: (-x[3], x[0], x[2]))
    os.makedirs(os.path.dirname(csv_out) or '.', exist_ok=True)
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["TF_ID", "TF_Name", "Gene", "Region_Count"])
        w.writerows(rows)
    print(f"Written {len(rows)} rows to {csv_out}")


# --- Standalone CLI ---------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Build final CSV report")
    ap.add_argument("--report", required=True, help="TF Gene Mapping Report path")
    ap.add_argument("--output", required=True, help="Output CSV path")
    args = ap.parse_args()
    run(args.report, args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
