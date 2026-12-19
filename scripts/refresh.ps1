# Trigger a data refresh in the running Docker stack. Usage: .\scripts\refresh.ps1 [-Vintages] [-Keys "cpi,ust_10y"]
param([switch]$Vintages, [string]$Keys = "")
$cmdArgs = @("compose", "exec", "backend", "python", "-m", "app.cli", "refresh")
if ($Vintages) { $cmdArgs += "--vintages" }
if ($Keys) { $cmdArgs += @("--keys", $Keys) }
docker @cmdArgs
