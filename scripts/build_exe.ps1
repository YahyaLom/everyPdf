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

# Internetten indirilen zip'lerde Windows MOTW engeli .NET dll'lerini bloklar;
# kullanici icin tek tiklik cozum bat'i pakete ekle
$bat = @"
@echo off
rem Ilk calistirma yardimcisi: Windows'un internetten indirilen dosyalara
rem koydugu engeli (Mark of the Web) kaldirir ve uygulamayi baslatir.
rem Sonraki acilislarda dogrudan PDFMasterPro.exe kullanabilirsiniz.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath '%~dp0' -Recurse -File | Unblock-File"
start "" "%~dp0PDFMasterPro.exe"
"@
Set-Content -Path "dist\PDFMasterPro\Baslat.bat" -Value $bat -Encoding ascii

# AGPL-3.0 dagitim kosulu: lisans metni paketle birlikte gitmeli
Copy-Item -Path "LICENSE" -Destination "dist\PDFMasterPro\LICENSE.txt" -Force
Copy-Item -Path "THIRD-PARTY-LICENSES.md" -Destination "dist\PDFMasterPro\THIRD-PARTY-LICENSES.md" -Force

# PyInstaller dosya tanitici(lari)ni birakmadan zip denenirse kilit hatasi olur - yeniden dene
$attempt = 0
while ($true) {
    try {
        Compress-Archive -Path "dist\PDFMasterPro\*" -DestinationPath "dist\PDFMasterPro-win64.zip" -Force -ErrorAction Stop
        break
    } catch {
        $attempt++
        if ($attempt -ge 5) { throw }
        Write-Host "Zip kilitli dosyaya takildi, yeniden deneniyor ($attempt/5)..."
        Start-Sleep -Seconds 3
    }
}
Write-Host "OK: dist\PDFMasterPro-win64.zip hazir" -ForegroundColor Green
