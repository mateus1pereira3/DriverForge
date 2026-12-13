# Constroi DriverForge.exe (app) e DriverForge-Setup.exe (instalador) com PyInstaller.
# Requer:  pip install pyinstaller
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install pyinstaller }
python -c "import webview" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install pywebview }

Write-Host "==> A construir DriverForge.exe (aplicação nativa)..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean --onefile --name DriverForge --noconsole `
    --icon "$root/assets/DriverForge.ico" `
    --collect-all webview --collect-all clr_loader --collect-all pythonnet --hidden-import clr `
    --distpath "$root/dist" --workpath "$root/build/work" --specpath "$root/build" `
    --add-data "$root/backend/ps;ps" `
    --add-data "$root/frontend;frontend" `
    --add-data "$root/VERSION;." `
    "$root/backend/app.py"

Write-Host "==> A construir DriverForge-Setup.exe (instalador)..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean --onefile --name DriverForge-Setup --console `
    --distpath "$root/dist" --workpath "$root/build/work" --specpath "$root/build" `
    --add-binary "$root/dist/DriverForge.exe;payload" `
    --add-data "$root/VERSION;." `
    --add-data "$root/installer/redist;redist" `
    "$root/installer/setup_stub.py"

Write-Host "`nConcluido. Artefactos em: $root\dist" -ForegroundColor Green
Get-ChildItem "$root/dist" | Format-Table Name, @{N='MB';E={[math]::Round($_.Length/1MB,1)}}
