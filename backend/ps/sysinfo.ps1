[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Informação do sistema (OS, CPU, GPU, RAM, modelo).
$ErrorActionPreference = 'SilentlyContinue'
try {
    $os   = Get-CimInstance Win32_OperatingSystem
    $cs   = Get-CimInstance Win32_ComputerSystem
    $cpu  = Get-CimInstance Win32_Processor | Select-Object -First 1
    $gpu  = Get-CimInstance Win32_VideoController | Where-Object { $_.Name } | Select-Object -First 1
    $bios = Get-CimInstance Win32_BIOS

    [ordered]@{
        ok           = $true
        os           = $os.Caption
        osVersion    = $os.Version
        build        = $os.BuildNumber
        arch         = $os.OSArchitecture
        computerName = $env:COMPUTERNAME
        manufacturer = $cs.Manufacturer
        model        = $cs.Model
        cpu          = $cpu.Name
        cores        = $cpu.NumberOfCores
        logical      = $cpu.NumberOfLogicalProcessors
        ramGB        = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
        gpu          = $gpu.Name
        gpuDriver    = $gpu.DriverVersion
        bios         = $bios.SMBIOSBIOSVersion
    } | ConvertTo-Json -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
