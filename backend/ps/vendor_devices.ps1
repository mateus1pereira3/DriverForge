[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
# Lista só dispositivos de hardware reais (PCI/USB) de gráfica, som e rede,
# para procurar o driver do fabricante. Exclui miniportas WAN, dispositivos
# virtuais e endpoints de áudio (altifalantes/microfones), que não têm driver
# próprio para atualizar.
$ErrorActionPreference = 'SilentlyContinue'
$out = @()
$d = Get-PnpDevice -PresentOnly | Where-Object {
  $_.Class -in @('Display', 'MEDIA', 'Net') -and ($_.InstanceId -match '^(PCI|USB)')
}
foreach ($x in $d) {
  $out += [pscustomobject]@{ name = $x.FriendlyName; class = $x.Class; status = $x.Status }
}
[pscustomobject]@{ ok = $true; devices = $out } | ConvertTo-Json -Depth 5 -Compress
