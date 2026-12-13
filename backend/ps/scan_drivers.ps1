[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Enumera todos os drivers assinados instalados (fonte: WMI Win32_PnPSignedDriver).
$ErrorActionPreference = 'Stop'
try {
    $drivers = Get-CimInstance -ClassName Win32_PnPSignedDriver -ErrorAction Stop |
        Where-Object { $_.DeviceName } |
        ForEach-Object {
            $date = $null
            if ($_.DriverDate) {
                try { $date = ([datetime]$_.DriverDate).ToString('yyyy-MM-dd') } catch { $date = $null }
            }
            [pscustomobject]@{
                deviceName    = $_.DeviceName
                deviceClass   = $_.DeviceClass
                manufacturer  = $_.Manufacturer
                provider      = $_.DriverProviderName
                driverVersion = $_.DriverVersion
                driverDate    = $date
                deviceId      = $_.DeviceID
                infName       = $_.InfName
                signed        = [bool]$_.IsSigned
            }
        } | Sort-Object deviceClass, deviceName

    $out = [ordered]@{
        ok      = $true
        count   = @($drivers).Count
        drivers = @($drivers)
    }
    $out | ConvertTo-Json -Depth 5 -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
