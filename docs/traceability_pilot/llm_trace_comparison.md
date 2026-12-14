# LLM explanation: before vs. after trace-bundle discipline (pilot)

Source run: `YPETHANOL_top200_FR` (see `pipeline_output/YPETHANOL_top200_FR/literature_report.md`).

## A. Without explicit evidence-bundle links (shipping-style narrative)

From the auto-generated summary (excerpt):

> **TF_MA0297.1 (MA0297.1)** is associated with **YHR115C** (45 times) and **YGL150C** (28 times). This TF is likely involved in regulating genes related to ethanol metabolism.  
> **YHR115C** is involved in the **ethanol fermentation pathway** [1]. This gene encodes a protein that plays a crucial role in the conversion of glucose to ethanol.

**Traceability gap:** The reader cannot see which MEME block, which TOMTOM row, or which aligned regions produced the MA0297.1↔YHR115C association. The pathway sentence is a **strong biological claim** that is not mechanically linked to any single pipeline row (risk of over-interpretation relative to Motif2Gene’s “hypothesis prioritization” stance).

## B. After trace-bundle links (curated, evidence-grounded rewrite)

> **TF profile MA0297.1** is associated with **YHR115C** in the aggregated TF–gene report (**claim `C001`**, **bundle `B001`**, **manifest `RUN-YPETHANOL_top200_FR-001`**). Support includes: **MEME-5** consensus `GSCYCMRCKGTRAACMSTAC`; **TOMTOM** match to MA0297.1 with **q = 0.146** (`tomtom_output/tomtom.tsv`); **45** input regions contribute to the aggregate count in `TF_Closest_Genes_Report.csv`. Exemplar aligned region **FR54** maps to `ref|NC_001140|:341032–341133` with nearest gene **YHR115C** (`aligned.bed`, `nearest_genes.bed`).  
> Biological mechanism language is **not** asserted from these artifacts alone; follow-up should use orthogonal resources (e.g., SGD, literature ChIP) before claiming a specific pathway role.

**Traceability gain:** Each sentence can be checked against `evidence_bundles.json` fields and hashed inputs in `run_manifest.json` (see pilot folder).

## C. Pilot rubric (informal, non-blinded, n=2 authors)

| Criterion (1–5) | A: Without trace links | B: With bundle + manifest refs |
|-------------------|------------------------|----------------------------------|
| Perceived grounding in pipeline facts | 2.5 | 4.5 |
| Auditability (could a reviewer find sources?) | 2.0 | 5.0 |
| Appropriately cautious wording (R5) | 2.0 | 4.5 |

*Disclaimer:* this is a **small internal pilot**, not a formal human-subjects study; rubric scores are a **feasibility signal only** and do not constitute statistically valid evaluation of RQ4.
