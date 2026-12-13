[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Faz backup (exporta) de todos os drivers de terceiros instalados.
# Requer administrador. -Destination : pasta de destino (opcional).
param([string]$Destination = "")
$ErrorActionPreference = 'Stop'
try {
    if (-not $Destination) {
        $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
        $Destination = Join-Path $env:USERPROFILE "DriverForge_Backup_$stamp"
    }
    if (-not (Test-Path $Destination)) {
        New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    }
    $res = Export-WindowsDriver -Online -Destination $Destination -ErrorAction Stop
    [ordered]@{
        ok          = $true
        destination = $Destination
        count       = @($res).Count
    } | ConvertTo-Json -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
