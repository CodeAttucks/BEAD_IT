# Owner-approved isolated Kiri HTTPS synthetic approver only.
[CmdletBinding(DefaultParameterSetName='Provision')]
param(
    [Parameter(ParameterSetName='Inspect')][switch]$InspectProfile,
    [Parameter(ParameterSetName='Configure')][switch]$ConfigureProfile
)
$mode = if ($InspectProfile) { 'inspect-profile' } elseif ($ConfigureProfile) { 'configure-profile' } else { 'provision' }
$ErrorActionPreference = 'Stop'
$identity = 'beadit-kiri-tls-identity-1'
$envFile = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls\.env.kiri-tls'
$helper = Join-Path (Split-Path -Parent $PSScriptRoot) 'deployment\kiri_approver.py'
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf) -or
    -not (Test-Path -LiteralPath $helper -PathType Leaf)) {
    throw 'Expected isolated credential file or provisioning helper missing.'
}

$labels = docker --context kiri inspect $identity --format '{{json .Config.Labels}}'
if ($LASTEXITCODE -ne 0) { throw 'Identity container not found.' }
$labels = $labels | ConvertFrom-Json
if ($labels.'com.docker.compose.project' -ne 'beadit-kiri-tls' -or
    $labels.'com.docker.compose.service' -ne 'identity') {
    throw 'Unexpected container target. STOP.'
}
$state = docker --context kiri inspect $identity --format '{{.State.Status}}'
if ($LASTEXITCODE -ne 0 -or $state -ne 'running') { throw 'Identity is not running.' }
$bindings = docker --context kiri inspect $identity --format '{{json .HostConfig.PortBindings}}'
if ($LASTEXITCODE -ne 0 -or $bindings -notin @('{}','null')) {
    throw 'Identity unexpectedly publishes a host port. STOP.'
}
docker --context kiri image inspect python:3.12-slim --format '{{.Id}}' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Existing Python helper image is unavailable.' }
Write-Host 'PASS: Isolated identity target verified; no published identity port'

function Unprotect-Secret([Security.SecureString]$Secret) {
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Secret)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}
$admin = $null
$password = $null
$confirmation = $null
$secretLines = $null
$wire = $null
try {
    $secretLines = @(Get-Content -LiteralPath $envFile)
    $adminLine = @($secretLines | Where-Object { $_ -cmatch '^IDENTITY_ADMIN_PASSWORD=[0-9a-f]{64}$' })
    if ($adminLine.Count -ne 1) { throw 'Expected generated isolated administrator credential not found.' }
    $admin = $adminLine[0].Substring('IDENTITY_ADMIN_PASSWORD='.Length)
    if ($mode -eq 'provision') {
        $first = Read-Host 'Enter a new unique 32+ character ASCII password from your password manager' -AsSecureString
        $second = Read-Host 'Confirm the new approver password' -AsSecureString
        $password = Unprotect-Secret $first
        $confirmation = Unprotect-Secret $second
        if ($password -cne $confirmation -or $password -cnotmatch '^[!-~]{32,128}$') {
            throw 'Passwords did not match or failed the format check.'
        }
        foreach ($line in $secretLines) {
            if ($line -match '^[A-Z0-9_]+=.+$' -and $line.Substring($line.IndexOf('=') + 1) -ceq $password) {
                throw 'Approver password must not reuse any existing deployment credential.'
            }
        }
    }
    $runner = "import base64; exec(base64.b64decode('" +
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($helper)) + "'))"
    # Secrets are provided only on standard input, not command arguments, env, or files.
    $request = @{admin_password=$admin; mode=$mode}
    if ($mode -eq 'provision') { $request.approver_password = $password }
    $wire = $request | ConvertTo-Json -Compress
    $wire | docker --context kiri run --rm -i --pull never --network "container:$identity" --read-only --cap-drop ALL --security-opt no-new-privileges --entrypoint python python:3.12-slim -u -c $runner
    if ($LASTEXITCODE -ne 0) { throw 'Controlled operation did not complete. Do not retry until reviewed.' }
    Write-Host "PASS: Controlled operation completed ($mode)."
}
finally {
    if ($first) { $first.Dispose() }
    if ($second) { $second.Dispose() }
    Remove-Variable admin,adminLine,password,confirmation,secretLines,wire,request,first,second,line -ErrorAction SilentlyContinue
}
