$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$openssl = Get-Command openssl -ErrorAction SilentlyContinue
if (-not $openssl) { throw "OpenSSL is required to create the local Keycloak certificate. Install OpenSSL, then rerun." }
$dir = Join-Path (Get-Location) ".local/keycloak-tls"
$cert = Join-Path $dir "tls.crt"
$key = Join-Path $dir "tls.key"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
if ((Test-Path $cert) -or (Test-Path $key)) {
    if ((Test-Path $cert) -and (Test-Path $key)) {
        & openssl x509 -in $cert -noout -checkend 0
        if ($LASTEXITCODE -eq 0) { Write-Host "Existing Keycloak TLS certificate retained."; exit 0 }
    }
    throw "Incomplete or expired Keycloak TLS material at $dir. Back it up and replace deliberately; refusing to overwrite."
}
& openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 365 -keyout $key -out $cert -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,DNS:identity,IP:127.0.0.1" -addext "extendedKeyUsage=serverAuth"
if ($LASTEXITCODE -ne 0) { throw "OpenSSL failed to create the local certificate." }
& openssl x509 -in $cert -noout -subject -issuer -dates -ext subjectAltName
if ($LASTEXITCODE -ne 0) { throw "Generated certificate validation failed." }
Write-Host "Local self-signed certificate created. Trust it only on the pilot PC if browser trust is required."
