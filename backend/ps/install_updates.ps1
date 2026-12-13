[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Descarrega e instala drivers selecionados da fonte verificada (Windows Update).
# Requer privilégios de administrador.
# -IdsCsv : lista de UpdateIDs separada por vírgula. Vazio = instala todos.
param([string]$IdsCsv = "")
$ErrorActionPreference = 'Stop'
try {
    $ids = @()
    if ($IdsCsv) { $ids = $IdsCsv.Split(',') | ForEach-Object { $_.Trim() } | Where-Object { $_ } }

    $session  = New-Object -ComObject Microsoft.Update.Session
    $searcher = $session.CreateUpdateSearcher()
    $result   = $searcher.Search("IsInstalled=0 and Type='Driver' and IsHidden=0")

    $toProcess = New-Object -ComObject Microsoft.Update.UpdateColl
    foreach ($u in $result.Updates) {
        if ($ids.Count -eq 0 -or ($ids -contains $u.Identity.UpdateID)) {
            if (-not $u.EulaAccepted) { try { $u.AcceptEula() } catch {} }
            [void]$toProcess.Add($u)
        }
    }

    if ($toProcess.Count -eq 0) {
        @{ ok = $true; installed = 0; message = 'Nenhum driver correspondente encontrado para instalar.' } | ConvertTo-Json -Compress
        return
    }

    $downloader = $session.CreateUpdateDownloader()
    $downloader.Updates = $toProcess
    [void]$downloader.Download()

    $installer = $session.CreateUpdateInstaller()
    $installer.Updates = $toProcess
    $ires = $installer.Install()

    $items = @()
    for ($i = 0; $i -lt $toProcess.Count; $i++) {
        $rc = 0
        try { $rc = $ires.GetUpdateResult($i).ResultCode } catch {}
        $items += [pscustomobject]@{
            title      = $toProcess.Item($i).Title
            resultCode = $rc   # 2 = OK, 3 = OK c/ erros, 4 = falhou, 5 = cancelado
        }
    }

    [ordered]@{
        ok             = $true
        installed      = $toProcess.Count
        resultCode     = $ires.ResultCode
        rebootRequired = [bool]$ires.RebootRequired
        items          = $items
    } | ConvertTo-Json -Depth 5 -Compress
}
catch {
    @{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
