[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Diagnóstico: historial de ecrãs azuis (BSOD) e estado dos dispositivos de
# som, gráfica e rede. Só leitura.
$ErrorActionPreference = 'SilentlyContinue'

$mdDir = Join-Path $env:WINDIR 'Minidump'
$md = @()
if (Test-Path $mdDir) { $md = @(Get-ChildItem $mdDir -Filter *.dmp -File) }
$latest = $null
if ($md.Count -gt 0) {
  $latest = ($md | Sort-Object LastWriteTime -Descending | Select-Object -First 1).LastWriteTime.ToString('yyyy-MM-dd HH:mm')
}
$minidumps = [pscustomobject]@{ count = $md.Count; latest = $latest; dir = $mdDir }

# Eventos de BugCheck (ecrã azul) no registo do Sistema.
function New-Bug($e) {
  $full = $e.Message
  $m = ($full -replace '\s+', ' ').Trim()
  if ($m.Length -gt 180) { $m = $m.Substring(0, 180) }
  $code = $null
  if ($full -match '0x[0-9A-Fa-f]{8}') { $code = $matches[0].ToUpper() }
  return [pscustomobject]@{
    time   = $e.TimeCreated.ToString('yyyy-MM-dd HH:mm')
    code   = $code
    detail = $m
  }
}
$bugs = @()
try {
  $ev = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 1001; ProviderName = 'Microsoft-Windows-WER-SystemErrorReporting' } -MaxEvents 8 -ErrorAction Stop
  foreach ($e in $ev) { $bugs += (New-Bug $e) }
} catch {}
if ($bugs.Count -eq 0) {
  try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'BugCheck' } -MaxEvents 8 -ErrorAction Stop
    foreach ($e in $ev) { $bugs += (New-Bug $e) }
  } catch {}
}
# O registo de ecrãs azuis está ativo?
$dumpOn = $false
try {
  $cc = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl' -ErrorAction Stop
  $dumpOn = ([int]$cc.CrashDumpEnabled) -ne 0
} catch {}

# Encerramentos inesperados (Kernel-Power 41) — sinal de crash/corte de energia.
$kp = 0
try {
  $kp = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 41; ProviderName = 'Microsoft-Windows-Kernel-Power' } -MaxEvents 30 -ErrorAction Stop).Count
} catch {}

function Get-Devs($classes) {
  $out = @()
  $d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $classes -contains $_.Class }
  foreach ($x in $d) {
    $out += [pscustomobject]@{
      name    = $x.FriendlyName
      status  = $x.Status
      ok      = ($x.Status -eq 'OK')
    }
  }
  return , $out
}

$cats = [pscustomobject]@{
  sound   = (Get-Devs @('MEDIA', 'AudioEndpoint'))
  display = (Get-Devs @('Display'))
  network = (Get-Devs @('Net'))
}

[pscustomobject]@{
  ok                  = $true
  minidumps           = $minidumps
  bugchecks           = $bugs
  unexpectedShutdowns = $kp
  dumpEnabled         = $dumpOn
  categories          = $cats
} | ConvertTo-Json -Depth 6 -Compress
