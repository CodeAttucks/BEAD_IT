# Create fresh isolated-pilot secrets outside Git. Never change the live pilot.
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.duckdns\.org$')]
    [string]$Hostname
)
$ErrorActionPreference = 'Stop'
$Hostname = $Hostname.ToLowerInvariant()
$folder = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls'
$file = Join-Path $folder '.env.kiri-tls'
if (Test-Path $file) { throw 'Existing hosted-pilot credentials retained; do not regenerate.' }
if (Test-Path $folder) { throw 'Existing directory found. Verify ownership and ACL before proceeding.' }

# The directory is restricted before secrets are written; never print their values.
New-Item -ItemType Directory -Path $folder | Out-Null
$acl = New-Object System.Security.AccessControl.DirectorySecurity
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl.SetOwner($sid)
$acl.SetAccessRuleProtection($true, $false)
$rule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
$acl.AddAccessRule($rule)
Set-Acl -LiteralPath $folder -AclObject $acl

function New-RandomBytes {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ,$bytes
}
$lines = @("PILOT_PUBLIC_HOST=$Hostname")
foreach ($name in @('POSTGRES_PASSWORD','APP_DB_PASSWORD','IDENTITY_DB_ADMIN_PASSWORD',
                     'IDENTITY_DB_PASSWORD','IDENTITY_ADMIN_PASSWORD','PILOT_USER1_PASSWORD',
                     'PILOT_USER2_PASSWORD')) {
    $lines += "$name=$([BitConverter]::ToString((New-RandomBytes)).Replace('-','').ToLowerInvariant())"
}
$key = [Convert]::ToBase64String((New-RandomBytes))
$lines += ('PILOT_FIELD_KEYS=''{"v1":"' + $key + '"}''')
$lines += 'PILOT_FIELD_KEY_VERSION=v1'
$stream = [IO.File]::Open($file, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
try {
    $writer = New-Object IO.StreamWriter($stream, [Text.Encoding]::ASCII)
    try { $lines | ForEach-Object { $writer.WriteLine($_) } } finally { $writer.Dispose() }
} finally { $stream.Dispose() }
Write-Host "Fresh Kiri trusted-TLS credentials created in restricted local directory: $file"
Write-Host 'Never paste the file, credentials, tokens, or screenshots into chat or Git.'
