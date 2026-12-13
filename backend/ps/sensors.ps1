[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Temperaturas e carga. GPU NVIDIA via nvidia-smi (fiável). CPU via WMI
# (muitas vezes indisponível em desktops — devolve nulo nesse caso).
$ErrorActionPreference = 'SilentlyContinue'

$gpu = $null
try {
  $smi = & nvidia-smi --query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits 2>$null
  if ($smi) {
    $line = @(@($smi) | Where-Object { $_ -match '\S' })[0]
    $p = $line -split ',\s*'
    $gpu = [pscustomobject]@{
      name    = $p[0].Trim()
      temp    = [int]$p[1]
      load    = [int]$p[2]
      memUsed = [int]$p[3]
      memTotal = [int]$p[4]
    }
  }
} catch {}

$cpuTemp = $null
try {
  $t = Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop | Select-Object -First 1
  if ($t -and $t.CurrentTemperature) { $cpuTemp = [math]::Round(($t.CurrentTemperature / 10) - 273.15, 1) }
} catch {}

$cpuLoad = $null; $ramPct = $null
try { $cpuLoad = [int]((Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average) } catch {}
try {
  $os = Get-CimInstance Win32_OperatingSystem
  $ramPct = [int](100 - ($os.FreePhysicalMemory / $os.TotalVisibleMemorySize * 100))
} catch {}

[pscustomobject]@{ ok = $true; gpu = $gpu; cpuTemp = $cpuTemp; cpuLoad = $cpuLoad; ramPct = $ramPct } |
  ConvertTo-Json -Depth 5 -Compress
