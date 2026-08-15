@echo off
rem PDF Master Pro baslatici
cd /d "%~dp0"

if not exist ".venv" (
    echo Sanal ortam olusturuluyor...
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
)

".venv\Scripts\python.exe" -m app.main %*
