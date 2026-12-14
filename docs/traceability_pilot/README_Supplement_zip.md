# Supplementary Material
Paper: Requirements-Driven Traceability and Explainability for AI-Assisted Interpretation Pipelines: A Case Study Using Motif2Gene

## Contents
- `run_manifest.json`: Pilot run manifest with configuration and SHA-256 checksums.
- `evidence_bundles.json`: Claim-to-evidence bundle links generated for the archived run.
- `trace_validation_report.json`: Coverage/orphan metrics used in Section VII.
- `build_pilot_artifacts.py`: Script used to generate the pilot traceability artifacts.
- `llm_trace_comparison.md`: Before/after LLM narrative illustration with trace-link grounding.

## Reproduction
From repository root:
`python docs/traceability_pilot/build_pilot_artifacts.py`

Default input run directory:
`pipeline_output/YPETHANOL_top200_FR`

## Notes
- This supplement provides pilot artifacts for one archived run and one primary artifact class (aggregated TF–gene CSV claims), as discussed in the paper.
- The pilot is implemented as post-processing instrumentation and does not modify the core pipeline execution path.