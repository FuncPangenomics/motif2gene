# Transfer Motif2Gene to NCGR (run from DIS_SPRING repo root on your PC).
# Requires: OpenSSH client (scp) or rsync in PATH.
#
# Usage:
#   cd C:\Users\sriha\OneDrive\Documents\DIS_SPRING
#   .\deploy\ncgr\rsync_to_ncgr.ps1
#
# You will be prompted for your SSH password (do not commit passwords to git).

param(
    [string]$RemoteUser = "tvemuri",
    [string]$RemoteHost = "skylight.ncgr.org",
    [int]$Port = 42935,
    [string]$RemoteDir = "/home/tvemuri/Motif2Gene"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

# Stage input FASTAs
$stageIn = Join-Path $PSScriptRoot "staging\input\regions"
New-Item -ItemType Directory -Force -Path $stageIn | Out-Null
Copy-Item (Join-Path $RepoRoot "YPETHANOL_top200_FR.fa") $stageIn -Force
Copy-Item (Join-Path $RepoRoot "random_baseline\*.fa") $stageIn -Force

$sshTarget = "${RemoteUser}@${RemoteHost}"
$scpBase = @("-P", $Port, "-r")

Write-Host "==> Creating remote directory..."
ssh -p $Port $sshTarget "mkdir -p $RemoteDir"

Write-Host "==> Uploading application code (excludes large outputs)..."
# tar via ssh is reliable on Windows when rsync is missing
$exclude = @(
    ".git", "pipeline_output", "pipeline_outputs_random_null",
    "deploy/ncgr/staging", "__pycache__", ".venv", "venv", "node_modules"
)
Push-Location $RepoRoot
$tarArgs = Get-ChildItem -Force | Where-Object {
    $n = $_.Name
    $exclude -notcontains $n
} | ForEach-Object { $_.Name }

# PowerShell 5: use tar if available (Win10+)
if (Get-Command tar -ErrorAction SilentlyContinue) {
    $tmp = Join-Path $env:TEMP "motif2gene_upload.tar"
    tar -cf $tmp @tarArgs 2>$null
    scp @scpBase $tmp "${sshTarget}:${RemoteDir}/motif2gene_upload.tar"
    ssh -p $Port $sshTarget "cd $RemoteDir && tar -xf motif2gene_upload.tar && rm motif2gene_upload.tar"
    Remove-Item $tmp -Force
} else {
    Write-Warning "tar not found; falling back to scp of key folders (slower)."
    scp @scpBase "motif2gene", "app.py", "run_pipeline.py", "Dockerfile", "docker-compose.yml", "requirements.txt", ".streamlit", "scripts", "deploy" "${sshTarget}:${RemoteDir}/"
}

Write-Host "==> Uploading staged input FASTAs..."
ssh -p $Port $sshTarget "mkdir -p $RemoteDir/data/input/regions"
scp @scpBase "$stageIn\*" "${sshTarget}:${RemoteDir}/data/input/regions/"

$refStage = Join-Path $PSScriptRoot "staging\references\Yeast"
if (Test-Path (Join-Path $refStage "reference.fasta")) {
    Write-Host "==> Uploading Yeast reference..."
    ssh -p $Port $sshTarget "mkdir -p $RemoteDir/data/references/Yeast"
    scp @scpBase "$refStage\*" "${sshTarget}:${RemoteDir}/data/references/Yeast/"
} else {
    Write-Host "SKIP reference upload: run export_yeast_reference_from_docker.ps1 first, or copy FASTA+GFF manually."
}

Pop-Location
Write-Host "Done. SSH in and run: cd $RemoteDir && docker compose -f docker-compose.yml -f deploy/ncgr/docker-compose.ncgr.yml up --build -d"
