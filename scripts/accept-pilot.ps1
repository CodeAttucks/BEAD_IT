$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Test-Path ".local/keycloak-tls/tls.crt") -or -not (Test-Path ".local/keycloak-tls/tls.key")) { throw "Missing local Keycloak TLS certificate/key. Run scripts/prepare-keycloak-tls.ps1." }

if (-not (Test-Path ".env.pilot")) {
    throw "Missing .env.pilot. Run scripts/start-pilot.ps1 once to generate local-only credentials."
}

function Invoke-Docker([string[]]$Arguments) {
    & docker --context kiri @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Docker/Kiri command failed: docker --context kiri $($Arguments -join ' ')"
    }
}

Invoke-Docker @("version")
Invoke-Docker @("compose", "version")
Invoke-Docker @("compose", "--env-file", ".env.pilot", "config", "--quiet")

$frontend = "http://127.0.0.1:3000/"
$discovery = "https://localhost:6443/realms/beadit/.well-known/openid-configuration"
function Wait-Http([string]$Url, [string]$Name) {
    for ($attempt = 1; $attempt -le 30; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -TimeoutSec 5 -UseBasicParsing
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
                Write-Host "$Name HTTP check passed"
                return
            }
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    throw "$Name did not become healthy at $Url"
}

Wait-Http $frontend "Frontend"
Wait-Http $discovery "Keycloak OIDC discovery"

Invoke-Docker @("compose", "--env-file", ".env.pilot", "exec", "-T", "api", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/openapi.json', timeout=5)")
Invoke-Docker @("compose", "--env-file", ".env.pilot", "--profile", "acceptance", "run", "--rm", "acceptance")

# Exercise the real worker container lifecycle after database-backed recovery tests.
Invoke-Docker @("compose", "--env-file", ".env.pilot", "restart", "worker")
Invoke-Docker @("compose", "--env-file", ".env.pilot", "ps")

Write-Host "Automated local checks completed. Complete browser login, tenant A/B, role, logout, session-expiry, and post-restart task checks using docs/release/KIRI_TODAY_CHECKLIST.md."
