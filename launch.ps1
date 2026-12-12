# DriverForge — arranca o backend e abre a janela da app (Edge em modo --app).
# Uso:  powershell -ExecutionPolicy Bypass -File launch.ps1 [-Admin]
param([switch]$Admin)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# --- Elevação opcional (necessária para instalar drivers / backup / restauro) ---
if ($Admin) {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($id)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Start-Process powershell "-ExecutionPolicy Bypass -File `"$PSCommandPath`" -Admin" -Verb RunAs
        return
    }
}

# --- Localizar o Python ---
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command py -ErrorAction SilentlyContinue).Source }
if (-not $py) {
    [void][System.Windows.Forms.MessageBox]::Show("Python não foi encontrado. Instale o Python 3 e volte a tentar.")
    return
}

# --- Arrancar o servidor e ler o URL (linha DRIVERFORGE_READY) ---
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $py
$psi.Arguments = "`"$root\backend\server.py`""
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.CreateNoWindow = $true
$psi.WorkingDirectory = $root
$server = [System.Diagnostics.Process]::Start($psi)

$url = $null
for ($i = 0; $i -lt 50 -and -not $server.HasExited; $i++) {
    $line = $server.StandardOutput.ReadLine()
    if ($line -and $line.StartsWith("DRIVERFORGE_READY")) { $url = ($line -split ' ')[-1]; break }
}
if (-not $url) { $url = "http://127.0.0.1:8777" }

Write-Host "DriverForge a correr em $url"

# --- Localizar um browser Chromium (Edge, Chrome ou Brave) ---
$edge = @(
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "$env:ProgramFiles\BraveSoftware\Brave-Browser\Application\brave.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

$profileDir = Join-Path $env:LOCALAPPDATA "DriverForge\browserprofile"

if ($edge) {
    # Janela dedicada em modo app (sem barras de navegação), processo próprio.
    $args = "--app=$url --user-data-dir=`"$profileDir`" --window-size=1240,840 --no-first-run --disable-features=Translate"
    $win = Start-Process $edge $args -PassThru
    $win.WaitForExit()
} else {
    # Sem Edge: abre no navegador predefinido e espera que o utilizador feche.
    Start-Process $url
    Write-Host "Prima Enter nesta janela para fechar o DriverForge."
    [void][System.Console]::ReadLine()
}

# --- Encerrar o servidor ---
try { Invoke-RestMethod -Uri "$url/api/shutdown" -Method Post -TimeoutSec 3 | Out-Null } catch {}
if (-not $server.HasExited) { try { $server.Kill() } catch {} }
