# Run the web app outside Docker on Windows (PowerShell). Requires Node.js 20+.
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\frontend"
if (-not (Test-Path node_modules)) { npm install }
$env:BACKEND_URL = "http://localhost:8000"
npm run dev
