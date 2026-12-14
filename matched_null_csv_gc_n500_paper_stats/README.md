# CSV+GC shared null (n=500) — paper stats

Sets: **500**

| Metric | mean | median | min | max | nonzero |
|---|---:|---:|---:|---:|---:|
| Aligned | 200 | 200.0 | 200 | 200 | 500 |
| Gene overlap | 153.32 | 153.0 | 136 | 172 | 500 |
| Motifs (E<=0.05) | 0.856 | 0.0 | 0 | 7 | 237 |
| Unique TF matches | 0.938 | 0.0 | 0 | 28 | 116 |
| FIMO hits (q<=0.01) | 0.902 | 1.0 | 0 | 7 | 285 |
| FIMO unique motifs | 0.816 | 1.0 | 0 | 4 | 285 |

## Empirical p vs case studies

- YPETHANOL TF 60: 0/500 nulls >= 60 → p = 0.0020
- YPACETATE TF 30: 0/500 nulls >= 30 → p = 0.0020
- YPETHANOL FIMO 30: 0/500 nulls >= 30 → p = 0.0020
- YPACETATE FIMO 2: 112/500 nulls >= 2 → p = 0.2255

Per-set files are under `per_set/` (run_summary.json, TF reports, FIMO closest + hit-level, tf_gene_mapping, nearest_genes, integrated_report).