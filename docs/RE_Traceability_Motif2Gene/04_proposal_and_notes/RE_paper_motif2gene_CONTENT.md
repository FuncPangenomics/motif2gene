# RE Full Paper — Content Draft (pre-LaTeX)

IEEE conference target: 8–10 pages. Case study: Motif2Gene. Core RE contribution: requirements-driven traceability and evidence-grounded explainability for AI-assisted interpretation pipelines.

---

## Section architecture (IEEE)

| Sec | Title | Est. cols |
|-----|--------|-----------|
| — | Abstract + keywords | 1 para |
| I | Introduction | ~1.25 |
| II | Background and Motif2Gene | ~1 |
| III | Problem statement and research questions | ~0.5 |
| IV | Related work | ~1 |
| V | Requirements-driven traceability framework | ~2 |
| VI | Application to Motif2Gene (MVP/stretch, prototype sketch) | ~1.25 |
| VII | Evaluation design | ~1 |
| VIII | Discussion | ~0.5 |
| IX | Threats to validity | ~0.35 |
| X | Conclusion | ~0.25 |

---

## V. Framework (core prose)

### V.A Artifact types

- **SourceInput:** regions FASTA, reference FASTA, GFF/GFF3, motif database (e.g., JASPAR MEME format), optional chromosome name map.
- **Configuration:** `PipelineConfig` fields (paths, `run_mode`, MEME/TOMTOM parameters exposed to the runner), LLM provider/model/prompt template id.
- **IntermediateArtifact:** gene BED from GFF; Bowtie2 SAM; aligned BED; nearest/overlapping genes BED; MEME outputs; TOMTOM TSV; merged integration tables.
- **DerivedClaim:** rows in integrated CSV/JSON (TF–gene association, region–gene proximity, motif–TF match with scores).
- **EvidenceBundle:** structured object bundling artifact IDs + scores + rule ids used to justify one or more claims.
- **GeneratedExplanation:** optional LLM markdown report; sentence-level or bullet-level spans with required `evidence_bundle_ids`.
- **ValidationReport:** trace coverage report, orphan claim list, stale flags after change events.

### V.B Trace link types (typed)

| Link | Meaning |
|------|---------|
| `derived_from` | downstream file produced from upstream |
| `configured_by` | output depends on parameter set |
| `matched_against` | motif match used database version D |
| `supports` | artifact provides evidential support for claim |
| `explains` | NL span restates or summarizes supported claims |
| `invalidates` | change event marks prior claim or bundle stale |
| `manifested_in` | artifact recorded under `run_manifest_id` |

### V.C Run manifest (minimum fields)

`run_id`, timestamps, input checksums (SHA-256), tool names + versions (Bowtie2, MEME 5.x, TOMTOM, Python package versions), reference assembly id, GFF release label, JASPAR release, all output paths, LLM model id + prompt template hash (if used).

### V.D Evidence bundle (minimum fields)

`bundle_id`, `claim_ids[]`, `supporting_region_ids`, alignment coordinates ref, `meme_motif_ids`, `tomtom_hit_ids`, `gene_mapping_records`, `scores_thresholds` (q-value, distance), `run_manifest_id`.

### V.E Consistency rules (examples)

1. No `DerivedClaim` without ≥1 `EvidenceBundle.supports`.
2. Every LLM span that names a TF, gene, motif, or phenotype must cite ≥1 `bundle_id`.
3. Every `EvidenceBundle` references exactly one `run_manifest_id`.
4. Claims depending on an annotation whose checksum changed → `stale=true` until recomputed.
5. NL must not assert stronger causality than structured claims allow (hypothesis prioritization, not proof).

---

## VI. Case study — Motif2Gene mapping

**Existing:** Dockerized pipeline; Streamlit + CLI; steps: GFF→BED, Bowtie2, SAM→BED, nearest genes, MEME, TOMTOM, integrate, TF→gene reports; CSV/JSON; optional `llm_literature` summaries.

**MVP (proposed):** emit `run_manifest.json` + `evidence_bundles.json` (or equivalent embedded in JSON-LD); stable IDs on integrated rows; post-pass linker from MEME/TOMTOM/BED to claim rows.

**Stretch:** forward graph for impact; Streamlit trace dashboard (coverage, missing links).

**Illustrative numbers** (from published abstract): e.g., YPETHANOL 194/200 aligned, 15 motifs, 28 TF matches; YPACETATE 196 aligned, 10 TF matches — shows stage-dependent variability motivating trace links.

---

## Framework diagram (Mermaid — for slides or Pandoc; LaTeX uses TikZ in `.tex`)

```mermaid
flowchart LR
  subgraph inputs [SourceInputs]
    R[RegionsFASTA]
    Ref[ReferenceFASTA]
    GFF[GFF]
    DB[JASPAR_DB]
  end
  subgraph stages [PipelineStages]
    S1[GFF_to_BED]
    S2[Bowtie2]
    S3[SAM_to_BED]
    S4[GeneMap]
    S5[MEME]
    S6[TOMTOM]
    S7[Integrate]
    S8[TF_gene_report]
  end
  subgraph outputs [Artifacts_and_Claims]
    EB[EvidenceBundles]
    DC[DerivedClaims]
    M[RunManifest]
  end
  subgraph gen [OptionalGenAI]
    LLM[LLM_explanations]
  end
  subgraph chk [TraceChecks]
    TC[Trace_coverage]
    ST[Stale_detection]
  end
  inputs --> stages --> outputs
  outputs --> LLM
  outputs --> chk
  LLM --> chk
  M --> EB
  EB --> DC
```

---

## Traceability example table (one synthetic TF–gene claim)

| Claim / span | Link type | Supporting artifact(s) | Notes |
|--------------|-----------|-------------------------|--------|
| Row C001: TF **Gcr1** associated with gene **YLR014C** | `supports` | `tomtom.tsv` hit T12; `meme.txt` motif M3; `nearest_genes.bed` record G045 | TOMTOM q-value threshold from manifest |
| C001 | `manifested_in` | `run_manifest.json` id RUN-2026-0412 | Tool versions + DB checksums |
| LLM sentence S7 mentioning Gcr1–YLR014C | `explains` | `bundle_B001` → C001 | S7 must list `bundle_B001` |
| Updated GFF checksum | `invalidates` | all bundles using `gene_mapping` from old GFF | forward impact (stretch) |

---

## VII. Evaluation (metrics + protocol)

- **Trace coverage:** fraction of claims with valid `bundle_id`; fraction of LLM sentences with ≥1 bundle; count orphans.
- **Reproducibility:** re-run from manifest + archived inputs; compare hashes/counts of aligned regions, motifs, TF hits, top-N claim keys.
- **Expert review:** Likert on grounding, auditability, trust (with vs without enforced bundle IDs on same outputs).
- **Change scenarios:** new GFF; new JASPAR; MEME width change; prompt-only change — record which artifact classes invalidate.

---

## RQ → section map

| RQ | Primary sections |
|----|------------------|
| RQ1 | V (requirements taxonomy), VI |
| RQ2 | V.B–V.D, Table trace example |
| RQ3 | V.B `invalidates`, VII change scenarios, VIII |
| RQ4 | VII metrics, expert review |

---

## Contributions (for intro)

1. Characterize traceability / trace-based explainability gaps in AI-assisted scientific pipelines.  
2. Typed artifact + trace-link model with manifest and evidence-bundle requirements.  
3. Consistency rules coupling structured claims to optional LLM outputs.  
4. Motif2Gene instantiation + evaluation protocol.  

This file is the **content gate** before final IEEE LaTeX polish; the companion file is `RE_paper_motif2gene_ieee.tex`.
