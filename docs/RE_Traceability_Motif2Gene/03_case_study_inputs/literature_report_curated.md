## YPETHANOL_top200_FR Literature-Grounded Interpretation (Curated)

### Run context
- Input regions: 200
- Aligned regions: 194 (97.0%)
- Regions with nearest-gene assignment: 194
- Regions overlapping annotated genes: 165 (85.1% of aligned)
- Motifs discovered (MEME): 15
- TF matches (TOMTOM): 28

### What this run supports
The YPETHANOL phenotype produced a high-coverage mapping and motif-matching result, so the inferred TF-gene links are suitable for hypothesis prioritization and follow-up experiments. The workflow combines sequence alignment, motif discovery, and motif-to-TF comparison using established tools and databases [1-4].

In this run, high-count TF-gene pairs include `MA0297.1 -> YHR115C` and `MA0277.1/MA0287.1 -> YGL210W` (from `TF_Closest_Genes_Report.csv`). These should be treated as candidate regulatory associations rather than confirmed direct regulation until experimentally validated.

### Biological interpretation (conservative)
Ethanol and broader environmental stress in yeast are known to trigger large transcriptional reprogramming programs [5]. Therefore, candidate regulators and target genes highlighted here are biologically plausible as stress-responsive hypotheses, but specific mechanistic claims for individual ORFs should be checked against curated gene resources (e.g., SGD) before inclusion in manuscripts [6].

### Recommended follow-up experiments
1. **TF occupancy validation**: ChIP-qPCR or ChIP-seq for top candidate TF motifs near the highest-priority genes.
2. **Promoter perturbation**: motif-disruption reporter assays on candidate promoter regions.
3. **Gene-level validation**: CRISPRi/knockout or overexpression of top genes under ethanol conditions.
4. **Condition specificity**: compare YPETHANOL predictions against another condition with lower overlap/alignment to identify ethanol-specific candidates.

## References
[1] Langmead B, Salzberg SL. Fast gapped-read alignment with Bowtie 2. *Nat Methods*. 2012;9:357-359. doi:10.1038/nmeth.1923  
[2] Bailey TL, Johnson J, Grant CE, Noble WS. The MEME Suite. *Nucleic Acids Res*. 2015;43(W1):W39-W49. doi:10.1093/nar/gkv416  
[3] Gupta S, Stamatoyannopoulos JA, Bailey TL, Noble WS. Quantifying similarity between motifs. *Genome Biol*. 2007;8(2):R24. doi:10.1186/gb-2007-8-2-r24  
[4] Rauluseviciute I, Riudavets-Puig R, Blanc-Mathieu R, et al. JASPAR 2024: 20th anniversary of the open-access database of transcription factor binding profiles. *Nucleic Acids Res*. 2024;52(D1):D174-D182. doi:10.1093/nar/gkad1059  
[5] Gasch AP, Spellman PT, Kao CM, et al. Genomic expression programs in the response of yeast cells to environmental changes. *Mol Biol Cell*. 2000;11(12):4241-4257. doi:10.1091/mbc.11.12.4241  
[6] Engel SR, Wong ED, Nash RS, et al. New data and collaborations at the Saccharomyces Genome Database: updated reference genome, alleles, and the Alliance of Genome Resources. *Genetics*. 2022;220(4):iyab224. doi:10.1093/genetics/iyab224
