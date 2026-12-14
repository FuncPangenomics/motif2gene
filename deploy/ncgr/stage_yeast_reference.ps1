# Copy yeast reference from Thesis FR_SEQUENCES into deploy staging for NCGR upload.
$RefDir = "C:\Users\sriha\OneDrive\Documents\Thesis\FR_SEQUENCES\FR_SEQUENCES\ref"
$Out = Join-Path $PSScriptRoot "staging\references\Yeast"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

Copy-Item (Join-Path $RefDir "saccharomyces_cerevisiae_R64-2-1_20150113.gff") (Join-Path $Out "annotations.gff") -Force
Copy-Item (Join-Path $RefDir "S288C_reference_sequence_R64-2-1_20150113.fsa") (Join-Path $Out "reference.fasta") -Force

$metaPath = Join-Path $PSScriptRoot "yeast_meta.json"
if (Test-Path $metaPath) {
  Copy-Item $metaPath (Join-Path $Out "meta.json") -Force
} else {
  @{ display_name = "Yeast-S288C"; fasta_filename = "reference.fasta"; gff_filename = "annotations.gff" } |
    ConvertTo-Json | Set-Content (Join-Path $Out "meta.json") -Encoding UTF8
}

Write-Host "Staged to $Out"
Get-ChildItem $Out | Format-Table Name, Length
