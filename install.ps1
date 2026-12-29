# Instala a skill DIRETOR STUDIO nas pastas de skills das IAs (Windows PowerShell).
# Uso: powershell -ExecutionPolicy Bypass -File .\install.ps1 [-Projeto] [codex] [claude] [cursor] [gemini] [agents]
param([switch]$Projeto, [Parameter(ValueFromRemainingArguments = $true)][string[]]$Alvos)
$ErrorActionPreference = "Stop"
$Src = Split-Path -Parent $MyInvocation.MyCommand.Path
$Nome = "diretor-studio"
if (-not $Alvos -or $Alvos.Count -eq 0) { $Alvos = @("agents", "claude", "cursor", "gemini") }
$Base = if ($Projeto) { (Get-Location).Path } else { $env:USERPROFILE }

function Destino($a) {
  switch ($a) {
    { $_ -in @("codex", "agents") } { return (Join-Path $Base ".agents\skills") }
    "claude" { return (Join-Path $Base ".claude\skills") }
    "cursor" { return (Join-Path $Base ".cursor\skills") }
    "gemini" { return (Join-Path $Base ".gemini\skills") }
    default { throw "Opção desconhecida: $a" }
  }
}

foreach ($a in $Alvos) {
  $D = Destino $a.ToLower()
  $Dest = Join-Path $D $Nome
  New-Item -ItemType Directory -Force -Path $D | Out-Null
  if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  Get-ChildItem -Force -Path $Src | Where-Object { $_.Name -notin @(".git", "__pycache__") } | ForEach-Object {
    Copy-Item -Recurse -Force -Path $_.FullName -Destination $Dest
  }
  Get-ChildItem -Recurse -Directory -Filter "__pycache__" -Path $Dest | Remove-Item -Recurse -Force
  Write-Host "Instalado ($a): $Dest"
}
Write-Host ""
Write-Host "Dependências: python -m pip install -r <pasta da skill>\requirements.txt  (e ffmpeg no PATH)"
