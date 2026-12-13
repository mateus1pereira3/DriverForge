[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Cria um ponto de restauro do sistema antes de instalar drivers.
# Requer administrador e Proteção do Sistema ativa.
param([string]$Description = "DriverForge - antes de atualizar drivers")
$ErrorActionPreference = 'Stop'
try {
    try { Enable-ComputerRestore -Drive "$env:SystemDrive\" -ErrorAction SilentlyContinue } catch {}
    # Remove o limite de 1 ponto/24h para esta operação intencional.
    try {
        New-ItemProperty -Path "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore" `
            -Name "SystemRestorePointCreationFrequency" -Value 0 -PropertyType DWord -Force -ErrorAction SilentlyContinue | Out-Null
    } catch {}
    Checkpoint-Computer -Description $Description -RestorePointType MODIFY_SETTINGS -ErrorAction Stop
    @{ ok = $true; message = 'Ponto de restauro criado com sucesso.' } | ConvertTo-Json -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
