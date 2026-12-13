[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Procura drivers desatualizados/em falta na fonte pública verificada da Microsoft
# (Windows Update Agent). Só devolve updates do tipo Driver, todos WHQL-assinados.
$ErrorActionPreference = 'Stop'
try {
    $session  = New-Object -ComObject Microsoft.Update.Session
    $searcher = $session.CreateUpdateSearcher()
    # Fonte oficial: Windows Update / Microsoft Update Catalog.
    $result = $searcher.Search("IsInstalled=0 and Type='Driver' and IsHidden=0")

    $items = @()
    foreach ($u in $result.Updates) {
        try {
            $verDate = $null
            try { if ($u.DriverVerDate) { $verDate = ([datetime]$u.DriverVerDate).ToString('yyyy-MM-dd') } } catch {}
            $sizeMB = 0
            try { $sizeMB = [math]::Round(($u.MaxDownloadSize / 1MB), 2) } catch {}
            $items += [pscustomobject]@{
                id           = $u.Identity.UpdateID
                title        = $u.Title
                driverClass  = "$($u.DriverClass)"
                manufacturer = "$($u.DriverManufacturer)"
                model        = "$($u.DriverModel)"
                provider     = "$($u.DriverProvider)"
                driverVerDate= $verDate
                sizeMB       = $sizeMB
                eulaAccepted = [bool]$u.EulaAccepted
            }
        } catch { continue }
    }

    [ordered]@{
        ok      = $true
        count   = @($items).Count
        updates = @($items)
    } | ConvertTo-Json -Depth 5 -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
