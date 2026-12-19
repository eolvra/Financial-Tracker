# Run the API outside Docker on Windows (PowerShell). Requires Python 3.12+ and a running PostgreSQL.
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m app.cli init
uvicorn app.main:app --reload --port 8000
