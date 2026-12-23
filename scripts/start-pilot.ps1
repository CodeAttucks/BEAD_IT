$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
./scripts/prepare-keycloak-tls.ps1
if ($LASTEXITCODE -ne 0) { throw "Keycloak TLS preparation failed" }
# Fail before changing local files if the authorized runtime is unavailable.
docker --context kiri version
if ($LASTEXITCODE -ne 0) { throw "Kiri Docker context unavailable" }
docker --context kiri compose version
if ($LASTEXITCODE -ne 0) { throw "Kiri Compose unavailable" }
docker --context kiri info --format '{{.NCPU}} CPUs; {{.MemTotal}} bytes memory'
if ($LASTEXITCODE -ne 0) { throw "Kiri resource check failed" }
docker --context kiri ps -a
if ($LASTEXITCODE -ne 0) { throw "Kiri container inventory failed" }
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
    $hasKeys = [bool]($lines -match "^PILOT_FIELD_KEYS=")
    $hasVersion = [bool]($lines -match "^PILOT_FIELD_KEY_VERSION=")
    if ($hasKeys -ne $hasVersion) { throw "Incomplete field key configuration; restore original keys" }
    if (-not $hasKeys) {
        $bytes = New-Object byte[] 32
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        $rng.GetBytes($bytes)
        $rng.Dispose()
        $value = [Convert]::ToBase64String($bytes)
        $lines += ('PILOT_FIELD_KEYS=''{"v1":"' + $value + '"}''')
        $lines += "PILOT_FIELD_KEY_VERSION=v1"
    }
    $lines | Set-Content -Encoding ascii ".env.pilot"
}
docker --context kiri compose --env-file .env.pilot config --quiet
if ($LASTEXITCODE -ne 0) { throw "Invalid compose configuration" }
docker --context kiri compose --env-file .env.pilot up -d --build
if ($LASTEXITCODE -ne 0) { throw "Pilot startup failed" }
docker --context kiri compose --env-file .env.pilot ps
if ($LASTEXITCODE -ne 0) { throw "Pilot status check failed" }
