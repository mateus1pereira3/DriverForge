[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Dispositivos PnP presentes e os que têm problemas (fonte: Get-PnpDevice).
$ErrorActionPreference = 'Stop'
try {
    $all = @(Get-PnpDevice -PresentOnly -ErrorAction Stop)
    $problems = @($all | Where-Object { $_.Status -ne 'OK' })

    $items = @($problems | ForEach-Object {
        $prob = ''
        try { $prob = "$($_.Problem)" } catch { $prob = '' }
        $pdesc = ''
        try { $pdesc = "$($_.ProblemDescription)" } catch { $pdesc = '' }
        [pscustomobject]@{
            name               = $_.FriendlyName
            class              = $_.Class
            status             = $_.Status
            instanceId         = $_.InstanceId
            problem            = $prob
            problemDescription = $pdesc
        }
    })

    $byClass = @($all | Group-Object Class | Sort-Object Count -Descending |
        Select-Object -First 16 | ForEach-Object {
            [pscustomobject]@{ class = $_.Name; count = $_.Count }
        })

    [ordered]@{
        ok           = $true
        total        = @($all).Count
        okCount      = @($all | Where-Object { $_.Status -eq 'OK' }).Count
        problemCount = @($problems).Count
        problems     = $items
        byClass      = $byClass
    } | ConvertTo-Json -Depth 5 -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
