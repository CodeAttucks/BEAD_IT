$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
docker --context kiri compose --env-file .env.pilot down
if ($LASTEXITCODE -ne 0) { throw "Pilot stop failed" }
