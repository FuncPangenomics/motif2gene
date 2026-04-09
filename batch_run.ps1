<#
  Run Motif2Gene for many phenotypes (e.g. 35) using one shared reference + GFF.

  Prerequisites:
  1. From this folder, your stack is up: docker compose up -d
  2. Mount your phenotype FASTAs (and optionally reference/GFF) into the container.
     Add to docker-compose.yml under motif2gene.volumes (adjust host path):
       - C:/path/to/your/batch_inputs:/batch:ro
     Then recreate: docker compose up -d
  3. Copy batch_manifest.example.csv to batch_manifest.csv and fill one row per
     phenotype. Column "regions_fasta" must be the path *inside the container*
     (e.g. /batch/my_pheno/regions.fa).

  Usage (PowerShell, from repo root):
    .\batch_run.ps1 -Manifest .\batch_manifest.csv `
      -ReferenceFasta /batch/reference.fa -Gff /batch/annotations.gff

  Optional:
    -JasparDb /path/in/container/JASPAR.meme
    -RunMode full | skip_motifs | report_only
    -YeastChromMapping  (if nearest_genes shows "regions with gene: 0" but alignments exist)
    -ComposeProject (if not running from this directory)

  Stops on first failure (exit code from docker compose exec).
#>
param(
    [Parameter(Mandatory = $false)]
    [string] $Manifest = "batch_manifest.csv",

    [Parameter(Mandatory = $true)]
    [string] $ReferenceFasta,

    [Parameter(Mandatory = $true)]
    [string] $Gff,

    [string] $JasparDb = "",
    [string] $OutputDir = "/app/output",
    [ValidateSet("full", "skip_motifs", "report_only")]
    [string] $RunMode = "full",

    # Same as Streamlit “Yeast chrom mapping” — required when FASTA uses NCBI accessions and GFF uses chrI…
    [switch] $YeastChromMapping,

    [string] $ComposeFile = "docker-compose.yml",
    [string] $ComposeProject = ""
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

if (-not (Test-Path -LiteralPath $Manifest)) {
    Write-Error "Manifest not found: $Manifest"
    exit 1
}

$rows = Import-Csv -LiteralPath $Manifest
if (-not $rows -or $rows.Count -lt 1) {
    Write-Error "Manifest is empty: $Manifest"
    exit 1
}

$composeArgs = @("compose", "-f", $ComposeFile)
if ($ComposeProject) {
    $composeArgs += @("-p", $ComposeProject)
}
$composeArgs += @("exec", "-T", "motif2gene")

foreach ($r in $rows) {
    $name = $r.name.Trim()
    $fasta = $r.regions_fasta.Trim()
    if (-not $name -or -not $fasta) {
        Write-Error "Row missing name or regions_fasta: name='$name' regions_fasta='$fasta'"
        exit 1
    }

    Write-Host "=== Batch: $name ===" -ForegroundColor Cyan

    $pyArgs = @(
        "python", "/app/run_pipeline.py",
        "--name", $name,
        "--output-dir", $OutputDir,
        "--run-mode", $RunMode,
        "--regions-fasta", $fasta,
        "--reference-fasta", $ReferenceFasta,
        "--gff", $Gff
    )
    if ($JasparDb) {
        $pyArgs += @("--jaspar-db", $JasparDb)
    }
    if ($YeastChromMapping) {
        $pyArgs += @("--yeast-chrom-mapping")
    }

    & docker @composeArgs @pyArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Pipeline failed for phenotype: $name (exit $LASTEXITCODE)"
        exit $LASTEXITCODE
    }
}

Write-Host "Batch finished. Outputs under ${OutputDir}/<name> on the pipeline-output volume." -ForegroundColor Green
