# Building the IEEE RE paper (Motif2Gene case study)

Primary LaTeX source: [RE_paper_motif2gene_ieee.tex](RE_paper_motif2gene_ieee.tex)

Pre-LaTeX content notes (framework, diagram Mermaid, trace table, evaluation): [RE_paper_motif2gene_CONTENT.md](RE_paper_motif2gene_CONTENT.md)

## Prerequisites

- A TeX distribution (**TeX Live** or **MiKTeX**) that includes **`IEEEtran.cls`** (IEEE conference template).
- Packages used: `amsmath`, `graphicx`, `cite`, `booktabs`, `tabularx`, `tikz` (with `arrows.meta`, `positioning`, `fit`, `calc`), `url`, `hyperref`.

## Compile

From the `docs` folder:

```bash
pdflatex RE_paper_motif2gene_ieee.tex
pdflatex RE_paper_motif2gene_ieee.tex
```

If `IEEEtran` is missing, install the `IEEEtran` LaTeX package for your distribution, or copy `IEEEtran.cls` into `docs/` per your course instructions.

Figure~2 in the paper expects [figures/motif2gene_traceability_architecture.png](figures/motif2gene_traceability_architecture.png) (Motif2Gene traceability diagram). Run `pdflatex` from `docs/` so the path resolves, or set `\graphicspath{{./}}` in the preamble if you compile from another working directory.

## Traceability pilot artifacts (for paper Section VII)

Regenerate JSON from an archived run (default: `pipeline_output/YPETHANOL_top200_FR`):

```bash
python docs/traceability_pilot/build_pilot_artifacts.py
```

Outputs: `docs/traceability_pilot/run_manifest.json`, `evidence_bundles.json` (~512 bundles for that run), `trace_validation_report.json`. LLM before/after text: `docs/traceability_pilot/llm_trace_comparison.md`.

## Length

Target is **8–10 IEEE two-column pages**. If the PDF is short, expand Related Work or Evaluation with your instructor’s expected depth; if long, move schema fragments to an appendix (if allowed) or tighten subsection II.

## Author block

Replace the placeholder `\author{...}` block in the `.tex` file with your name, affiliation, and email.
