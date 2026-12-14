# Run on your Windows PC (once) to copy the Yeast reference from the local Docker volume
# into deploy/ncgr/staging/references/Yeast/ for upload to NCGR.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$staging = Join-Path $PSScriptRoot "staging\references\Yeast"
New-Item -ItemType Directory -Force -Path $staging | Out-Null

docker run --rm `
  -v dis_spring_pipeline-data:/data:ro `
  -v "${staging}:/out" `
  alpine sh -c "cp -a /data/references/Yeast/. /out/"

Write-Host "Exported to: $staging"
Get-ChildItem $staging
