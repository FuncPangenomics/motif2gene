# Overleaf package — YEASTRACT+ TF–gene relation classification

**Title (matches poster):** Relation Classification of TF–Gene Regulatory Relations in YEASTRACT+

## Upload to Overleaf
1. Zip this folder (or use the prebuilt zip in Downloads).
2. Overleaf → New Project → Upload Project.
3. Set **main.tex** as the main document.
4. Compiler: pdfLaTeX (default).

## Compile locally
```text
pdflatex main
bibtex main
pdflatex main
pdflatex main
```

## Contents
- `main.tex` — publication-oriented ACM sigconf paper (YEASTRACT+ only)
- `references.bib` — bibliography
- `figures/` — pies, token freqs, sealed-test comparison
- `acmart.cls`, `ACM-Reference-Format.bst`, … — ACM class files from UNF/ACM template zip

## Scope note
This draft evaluates models on YEASTRACT+-grounded PubMed distant supervision only (no Motif2Gene case study).
