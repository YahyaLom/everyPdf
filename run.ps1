# PDF Master Pro baslatici (PowerShell)
# Ilk calistirmada sanal ortami kurar ve bagimliliklari yukler.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Sanal ortam olusturuluyor..." -ForegroundColor Cyan
    python -m venv .venv
    & ".\.venv\Scripts\python.exe" -m pip install --upgrade pip -q
    & ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt -q
}

& ".\.venv\Scripts\python.exe" -m app.main @args
