$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if ($true) {
    $lines = @(if (Test-Path ".env.pilot") { Get-Content ".env.pilot" })
    foreach ($name in @("POSTGRES_PASSWORD","APP_DB_PASSWORD","IDENTITY_ADMIN_PASSWORD","PILOT_USER1_PASSWORD","PILOT_USER2_PASSWORD")) {
        if ($lines -match "^$name=") { continue }
        $bytes = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        $rng.GetBytes($bytes)
        $rng.Dispose()
        $value = [BitConverter]::ToString($bytes).Replace("-","").ToLowerInvariant()
        $lines += "$name=$value"
    }
    $lines | Set-Content -Encoding ascii ".env.pilot"
}
docker compose --env-file .env.pilot config --quiet
if ($LASTEXITCODE -ne 0) { throw "Invalid compose configuration" }
docker compose --env-file .env.pilot up -d --build
if ($LASTEXITCODE -ne 0) { throw "Pilot startup failed" }
docker compose --env-file .env.pilot ps
