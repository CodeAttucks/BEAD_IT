# Read-only inspection by default. Apply only after verified isolated recovery.
[CmdletBinding()]
param(
    [switch]$Apply,
    [ValidatePattern('^[0-9a-f]{12}$')][string]$RecoveryRunId
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$identity = 'beadit-kiri-tls-identity-1'
$volume = 'beadit-kiri-tls_realm-import'
$envFile = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls\.env.kiri-tls'

function D([string[]]$arguments) {
    $result = & docker --context kiri @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Docker operation failed. Stop; do not print realm file or environment.' }
    return $result
}
$labels = (D @('inspect','--format','{{json .Config.Labels}}',$identity)) | ConvertFrom-Json
if ($labels.'com.docker.compose.project' -ne 'beadit-kiri-tls' -or
    $labels.'com.docker.compose.service' -ne 'identity' -or
    (D @('inspect','--format','{{.State.Status}}',$identity)) -ne 'running') {
    throw 'Expected running isolated HTTPS identity service.'
}
if ((D @('inspect','--format','{{json .HostConfig.PortBindings}}',$identity)) -notin @('{}','null')) {
    throw 'Unexpected published identity port.'
}
$mounts = (D @('inspect','--format','{{json .Mounts}}',$identity)) | ConvertFrom-Json
$match = @($mounts | Where-Object { $_.Type -eq 'volume' -and $_.Name -eq $volume -and
    $_.Destination -eq '/opt/keycloak/data/import' -and -not $_.RW })
if ($match.Count -ne 1) { throw 'Unexpected realm import mount.' }
$probe = @'
import base64, json, stat
from pathlib import Path
p = Path("/realm/beadit-realm.json")
data = json.loads(p.read_text())
assert data["realm"] == "beadit" and {u["username"] for u in data["users"]} == {"pilot-1", "pilot-2"}
clear = hashed = invalid = 0
for u in data["users"]:
    assert len(u["credentials"]) == 1
    c = u["credentials"][0]
    if c.get("type") != "password":
        invalid += 1
    elif "value" in c:
        clear += 1
    else:
        try:
            d, s = json.loads(c["credentialData"]), json.loads(c["secretData"])
            assert d["algorithm"] == "pbkdf2-sha256" and d["hashIterations"] >= 600000
            assert len(base64.b64decode(s["value"], validate=True)) == 32
            assert len(base64.b64decode(s["salt"], validate=True)) == 16
            hashed += 1
        except Exception:
            invalid += 1
print(json.dumps({"plaintext_credentials":clear,"hashed_credentials":hashed,"invalid_credentials":invalid,
                  "restricted_file":stat.S_IMODE(p.stat().st_mode)==0o600 and p.stat().st_uid==1000}))
'@
$runner = "import base64; exec(base64.b64decode('" + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($probe)) + "'))"
function Read-ImportSummary {
    $output = D @('run','--rm','--pull','never','--network','none','--read-only',
        '--cap-drop','ALL','--security-opt','no-new-privileges','--user','1000:0',
        '--mount',"type=volume,source=$volume,target=/realm,readonly",'--entrypoint','python',
        'python:3.12-slim','-c',$runner)
    return (($output -join '') | ConvertFrom-Json)
}
$before = Read-ImportSummary
Write-Host 'Realm import summary (before):'
$before | ConvertTo-Json
if (-not $Apply) { Write-Host 'Read-only inspection complete; no changes made.'; return }
if (-not $RecoveryRunId) { throw 'Supply the original verified recovery run ID.' }
if ($before.invalid_credentials -ne 0) { throw 'Unexpected import credential format; review first.' }
if ($before.plaintext_credentials -eq 0 -and $before.hashed_credentials -eq 2 -and $before.restricted_file) {
    Write-Host 'PASS: import already contains only restricted salted verifiers; no rewrite needed.'
    return
}
if (@(& git -C $root status --porcelain).Count -ne 0 -or $LASTEXITCODE -ne 0) {
    throw 'Expected clean reviewed worktree.'
}
$folder = Join-Path $env:LOCALAPPDATA "BEAD_IT\BEAD_IT-Secure-Backups\kiri-$RecoveryRunId"
$artifact = Join-Path $folder 'kiri-recovery.enc'
if (-not (Test-Path -LiteralPath $artifact -PathType Leaf) -or -not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw 'Expected retained archive or local credentials missing.'
}
$hash = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash
$valid = $false
foreach ($file in @(Get-ChildItem -LiteralPath $folder -Filter 'recovery-evidence*.json' -File)) {
    $e = Get-Content -LiteralPath $file.FullName -Raw | ConvertFrom-Json
    if ($e.result -eq 'PASS' -and $e.scope -eq 'isolated-synthetic-kiri-recovery' -and
        $e.archive_sha256 -eq $hash -and $e.disposable_cleanup -eq $true -and
        $e.forced_rls_and_two_tenant_isolation -eq $true -and $e.field_recovery_and_negative_checks -eq $true -and
        $e.identity_role_and_jwks -eq $true -and $e.certificate_key_and_acme -eq $true -and
        $e.trusted_source_https -eq $true) { $valid = $true; break }
}
if (-not $valid) { throw 'No matching successful isolated recovery evidence. Do not modify the live import yet.' }
$compose = @('compose','-f',(Join-Path $root 'compose.kiri-tls.yaml'),'-p','beadit-kiri-tls','--env-file',$envFile)
D ($compose + @('config','--quiet')) | Out-Null
# Rebuild only the bootstrap import file from the reviewed generator. The
# running Keycloak and database are not restarted, re-imported or modified.
D ($compose + @('run','--rm','--no-deps','--pull','never','realm-init')) | Out-Null
$after = Read-ImportSummary
Write-Host 'Realm import summary (after):'
$after | ConvertTo-Json
if ($after.plaintext_credentials -ne 0 -or $after.hashed_credentials -ne 2 -or
    $after.invalid_credentials -ne 0 -or -not $after.restricted_file) {
    throw 'Import remediation failed verification. Do not restart Keycloak or retry blindly.'
}
Write-Host 'PASS: isolated persisted import now contains only restricted salted verifiers'
Write-Host 'No identity service restart, database mutation, or password rotation was performed.'
