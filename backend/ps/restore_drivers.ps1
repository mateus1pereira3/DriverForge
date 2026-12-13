[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Restaura (reinstala) drivers a partir de uma pasta de cópia de segurança.
# Requer administrador. -Source : pasta do backup.
param([string]$Source = "")
$ErrorActionPreference = 'Stop'
try {
  if (-not $Source -or -not (Test-Path $Source)) { throw "Pasta de cópia de segurança não encontrada." }
  $infs = @(Get-ChildItem -Path $Source -Filter *.inf -Recurse -File)
  if ($infs.Count -eq 0) { throw "Não há ficheiros .inf nessa pasta." }
  $ok = 0; $fail = 0
  foreach ($i in $infs) {
    & pnputil /add-driver "$($i.FullName)" /install | Out-Null
    if ($LASTEXITCODE -eq 0) { $ok++ } else { $fail++ }
  }
  [ordered]@{ ok = $true; installed = $ok; failed = $fail; total = $infs.Count } | ConvertTo-Json -Compress
}
catch {
  @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
