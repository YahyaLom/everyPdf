# PDF Master Pro - Windows exe paketleme (PyInstaller)
# Kullanim:  .\scripts\build_exe.ps1
# Cikti:     dist\PDFMasterPro\PDFMasterPro.exe  +  dist\PDFMasterPro-win64.zip
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

# venv varsa onu, yoksa sistem python'unu kullan (CI uyumu)
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

& $py -m pip install pyinstaller -q
& $py -m PyInstaller --noconfirm --clean --windowed `
    --name "PDFMasterPro" `
    --icon "app\assets\app.ico" `
    --add-data "app\frontend;app\frontend" `
    --add-data "app\assets;app\assets" `
    --collect-all webview `
    app\main.py

if (-not (Test-Path "dist\PDFMasterPro\PDFMasterPro.exe")) {
    throw "Paketleme basarisiz: exe uretilmedi."
}
Compress-Archive -Path "dist\PDFMasterPro\*" -DestinationPath "dist\PDFMasterPro-win64.zip" -Force
Write-Host "OK: dist\PDFMasterPro-win64.zip hazir" -ForegroundColor Green
