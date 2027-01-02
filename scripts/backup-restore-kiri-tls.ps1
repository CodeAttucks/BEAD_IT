# Owner-authorized cold backup + isolated recovery drill. Windows PowerShell 5.1.
[CmdletBinding(DefaultParameterSetName='Backup')]
param(
    [Parameter(Mandatory=$true,ParameterSetName='Backup')][switch]$ApprovedMaintenance,
    [Parameter(Mandatory=$true,ParameterSetName='Resume')]
    [ValidatePattern('^[0-9a-f]{12}$')][string]$ResumeRunId
)

$ErrorActionPreference = 'Stop'
$resuming = $PSCmdlet.ParameterSetName -eq 'Resume'
if (-not $resuming -and -not $ApprovedMaintenance) { throw 'Approve the brief isolated HTTPS maintenance window first.' }
$maintenanceSeconds = $null
$archiveWorktreeCommit = $null
$project = 'beadit-kiri-tls'
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $env:LOCALAPPDATA 'BEAD_IT\kiri-trusted-tls\.env.kiri-tls'
$archiveHelper = Join-Path $root 'deployment\kiri_dr_archive.py'
$verifyHelper = Join-Path $root 'deployment\kiri_dr_verify.py'
$certImage = 'certbot/certbot:v5.11.0'
$runId = [Guid]::NewGuid().ToString('N').Substring(0,12)
$prefix = "beadit-kiri-dr-$runId"
$names = @('edge','frontend','api','worker','identity','db','identity-db')
$source = [ordered]@{
    'app-db'='beadit-kiri-tls_app-db'
    'identity-db'='beadit-kiri-tls_identity-db'
    'realm-import'='beadit-kiri-tls_realm-import'
    'edge-data'='beadit-kiri-tls_edge-data'
    'edge-config'='beadit-kiri-tls_edge-config'
    'public-tls'='beadit-kiri-public-tls'
    'acme'='beadit-kiri-acme'
}
$appTables = @('projects','grant_records','commercial_records','recommendations','audit_events',
    'agent_tasks','portfolios','programs','work_items','schedule_dependencies','budget_records',
    'change_requests','raid_items','contractors','contractor_performance','contractor_invoices',
    'executive_escalations','kpi_values','spatial_assets')
$identityTables = @('realm','user_entity','user_attribute','user_role_mapping','keycloak_role',
    'credential','client','component','component_config')
$containers = [Collections.Generic.List[string]]::new()
$volumes = [Collections.Generic.List[string]]::new()
$restored = @{}
$maintenance = $false
$backupComplete = $false
$recoveryComplete = $false
$cleanupOk = $true

function Invoke-KiriDocker([string[]]$a) {
    $result = & docker --context kiri @a
    if ($LASTEXITCODE -ne 0) { throw 'Docker operation failed. Stop and review; do not paste sensitive logs.' }
    return $result
}
# Native stderr may be terminating in Windows PowerShell 5.1. Suppress
# expected probe/cleanup errors only here, and always inspect the exit code.
function Invoke-KiriDockerAttempt([string[]]$a) {
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    $output = @(& docker --context kiri @a 2>$null)
    $code = $LASTEXITCODE
    return [pscustomobject]@{ ExitCode = $code; Output = $output }
}
function SourceName([string]$service) { "$project-$service-1" }
function Inspect([string]$name,[string]$format) { Invoke-KiriDocker @('inspect','--format',$format,$name) }
function Wait-Healthy([string]$name) {
    $until = [DateTime]::UtcNow.AddMinutes(3)
    do {
        if ((Inspect $name '{{.State.Health.Status}}') -eq 'healthy') { return }
        Start-Sleep -Seconds 2
    } while ([DateTime]::UtcNow -lt $until)
    throw 'Source service did not become healthy; review without deleting volumes.'
}
function Wait-Database([string]$name,[string]$database) {
    $until = [DateTime]::UtcNow.AddMinutes(3)
    do {
        $attempt = Invoke-KiriDockerAttempt @('exec',$name,'pg_isready','-h','127.0.0.1','-U','postgres','-d',$database)
        if ($attempt.ExitCode -eq 0) { return }
        Start-Sleep -Seconds 2
    } while ([DateTime]::UtcNow -lt $until)
    throw 'Restore database did not become ready.'
}
function Digest([string]$container,[string]$database,[string[]]$tables) {
    # All selected tables are small synthetic pilot tables. Only counts/hashes leave psql.
    $parts = foreach ($table in $tables) {
        "SELECT '$table' AS name,count(*) AS n,encode(sha256(convert_to(coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex') AS digest FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') AS h FROM public.$table t) s"
    }
    $query = 'SELECT jsonb_object_agg(name,jsonb_build_array(n,digest)) FROM (' + ($parts -join ' UNION ALL ') + ') q'
    $out = Invoke-KiriDocker @('exec','-e','PGOPTIONS=-c default_transaction_read_only=on',$container,
        'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d',$database,'-c',$query)
    return ($out -join '')
}
function SecureText([Security.SecureString]$secret) {
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}
function Runner([string]$path) {
    "import base64; exec(base64.b64decode('" + [Convert]::ToBase64String([IO.File]::ReadAllBytes($path)) + "'))"
}
function AddMount([string]$volume,[string]$target,[bool]$readonly) {
    $arg = "type=volume,source=$volume,target=$target"
    if ($readonly) { $arg += ',readonly' }
    return @('--mount',$arg)
}
function Start-Source {
    Invoke-KiriDocker @('start',(SourceName 'db'),(SourceName 'identity-db')) | Out-Null
    Wait-Healthy (SourceName 'db')
    Wait-Healthy (SourceName 'identity-db')
    Invoke-KiriDocker @('start',(SourceName 'identity'),(SourceName 'api'),(SourceName 'worker')) | Out-Null
    Wait-Healthy (SourceName 'api')
    Invoke-KiriDocker @('start',(SourceName 'frontend'),(SourceName 'edge')) | Out-Null
}
function Verify([string]$mode,[string]$image,[string]$network,[string[]]$mounts) {
    $parameters = @('run','--rm','--pull','never','--network',$network,'--user','0:0') +
        $mounts + @('--entrypoint','python',$image,'-u','-c',(Runner $verifyHelper),$mode)
    Invoke-KiriDocker $parameters | Write-Host
}

try {
    if (-not (Test-Path -LiteralPath $envFile -PathType Leaf) -or
        -not (Test-Path -LiteralPath $archiveHelper -PathType Leaf) -or
        -not (Test-Path -LiteralPath $verifyHelper -PathType Leaf)) { throw 'Missing expected isolated pilot files.' }
    $commit = (& git -C $root rev-parse HEAD)
    if ($LASTEXITCODE -ne 0 -or $commit -notmatch '^[0-9a-f]{40}$') { throw 'Cannot identify worktree revision.' }
    if (@(& git -C $root status --porcelain).Count -ne 0 -or $LASTEXITCODE -ne 0) { throw 'Expected clean reviewed worktree.' }
    $images = @{}
    foreach ($service in $names) {
        $name = SourceName $service
        $labels = (Inspect $name '{{json .Config.Labels}}') | ConvertFrom-Json
        if ($labels.'com.docker.compose.project' -ne $project -or $labels.'com.docker.compose.service' -ne $service -or
            (Inspect $name '{{.State.Status}}') -ne 'running') { throw 'Unexpected live container target.' }
        $images[$service] = Inspect $name '{{.Image}}'
    }
    foreach ($volume in $source.Values) {
        if ((Invoke-KiriDocker @('volume','inspect','--format','{{.Name}}',$volume)) -ne $volume) { throw 'Expected source volume missing.' }
    }
    foreach ($check in @(
        @{Service='db'; Volume='app-db'; Dest='/var/lib/postgresql/data'},
        @{Service='identity-db'; Volume='identity-db'; Dest='/var/lib/postgresql/data'},
        @{Service='identity'; Volume='realm-import'; Dest='/opt/keycloak/data/import'},
        @{Service='edge'; Volume='edge-data'; Dest='/data'},
        @{Service='edge'; Volume='edge-config'; Dest='/config'},
        @{Service='edge'; Volume='public-tls'; Dest='/certs'})) {
        $mounts = (Inspect (SourceName $check.Service) '{{json .Mounts}}') | ConvertFrom-Json
        $matched = @($mounts | Where-Object { $_.Type -eq 'volume' -and $_.Name -eq $source[$check.Volume] -and $_.Destination -eq $check.Dest })
        if ($matched.Count -ne 1) { throw 'Source mount mismatch.' }
    }
    foreach ($service in @('db','identity-db','identity','api','worker','frontend')) {
        if ((Inspect (SourceName $service) '{{json .HostConfig.PortBindings}}') -notin @('{}','null')) { throw 'Unexpected published backend port.' }
    }
    $edgeBindings = (Inspect (SourceName 'edge') '{{json .HostConfig.PortBindings}}') | ConvertFrom-Json
    $binding = @($edgeBindings.'9443/tcp')
    if (@($edgeBindings.PSObject.Properties).Count -ne 1 -or $binding.Count -ne 1 -or
        $binding[0].HostIp -ne '127.0.0.1' -or $binding[0].HostPort -ne '9443') { throw 'Unexpected edge binding.' }
    Invoke-KiriDocker @('image','inspect','--format','{{.Id}}',$certImage) | Out-Null
    $lines = @(Get-Content -LiteralPath $envFile)
    $hostLine = @($lines | Where-Object { $_ -cmatch '^PILOT_PUBLIC_HOST=[a-z0-9][a-z0-9-]*\.duckdns\.org$' })
    if ($hostLine.Count -ne 1) { throw 'Unexpected pilot hostname configuration.' }
    $pilotHost = $hostLine[0].Substring('PILOT_PUBLIC_HOST='.Length)
    $origin = "https://${pilotHost}:9443"
    $mapping = "${pilotHost}:9443:127.0.0.1"
    $jwksText = & curl.exe --noproxy '*' --resolve $mapping --fail --silent --show-error "$origin/realms/beadit/protocol/openid-connect/certs"
    if ($LASTEXITCODE -ne 0) { throw 'Trusted JWKS baseline failed.' }
    $jwks = ($jwksText -join '') | ConvertFrom-Json
    if (@($jwks.keys).Count -lt 1) { throw 'Missing original signing key baseline.' }
    if ($resuming) {
        # The old run ID locates only the archive, not Docker resources.
        # All disposable names continue to use a fresh random runId.
        $folder = Join-Path $env:LOCALAPPDATA "BEAD_IT\BEAD_IT-Secure-Backups\kiri-$ResumeRunId"
        $artifact = Join-Path $folder 'kiri-recovery.enc'
        if (-not (Test-Path -LiteralPath $artifact -PathType Leaf) -or (Get-Item -LiteralPath $artifact).Length -lt 100) {
            throw 'Retained encrypted archive missing or incomplete; do not overwrite it.'
        }
        $sha = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash
        $first = Read-Host 'Enter the EXISTING recovery passphrase for this archive' -AsSecureString
        $password = SecureText $first
        if ($password -cnotmatch '^[!-~]{32,128}$') { throw 'Invalid recovery passphrase format.' }
        $backupComplete = $true
        Write-Host "PASS: retained encrypted archive found; SHA256 $sha"
        Write-Host 'Resume mode: no source shutdown or new backup.'
    } else {
    $first = Read-Host 'Enter a NEW 32-128 character printable ASCII recovery passphrase from your password manager' -AsSecureString
    $second = Read-Host 'Confirm recovery passphrase (keep it separately from the backup)' -AsSecureString
    $password = SecureText $first
    $confirmation = SecureText $second
    if ($password -cne $confirmation -or $password -cnotmatch '^[!-~]{32,128}$') { throw 'Invalid passphrase or confirmation.' }
    foreach ($line in $lines) {
        if ($line -match '^[A-Z0-9_]+=.+$' -and $line.Substring($line.IndexOf('=')+1) -ceq $password) { throw 'Do not reuse deployment credentials.' }
    }
    $folder = Join-Path $env:LOCALAPPDATA "BEAD_IT\BEAD_IT-Secure-Backups\kiri-$runId"
    if (Test-Path -LiteralPath $folder) { throw 'Backup target already exists.' }
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl.SetOwner($sid)
    $acl.SetAccessRuleProtection($true,$false)
    $acl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')))
    Set-Acl -LiteralPath $folder -AclObject $acl
    $artifact = Join-Path $folder 'kiri-recovery.enc'
    Write-Host 'PASS: exact isolated stack, private ports, existing source volumes and images verified'
    Write-Host 'Starting approved maintenance window; do not interrupt or run Certbot.'
    $downtime = [Diagnostics.Stopwatch]::StartNew()
    $maintenance = $true
    # Stop ingress first, then every writer. Existing legacy pilot is not referenced.
    Invoke-KiriDocker @('stop','-t','60',(SourceName 'edge'),(SourceName 'frontend')) | Out-Null
    Invoke-KiriDocker @('stop','-t','60',(SourceName 'api'),(SourceName 'worker'),(SourceName 'identity')) | Out-Null
    $appDigest = Digest (SourceName 'db') 'beadit' $appTables
    $identityDigest = Digest (SourceName 'identity-db') 'keycloak' $identityTables
    Invoke-KiriDocker @('stop','-t','90',(SourceName 'db'),(SourceName 'identity-db')) | Out-Null
    foreach ($service in @('db','identity-db')) {
        if ((Inspect (SourceName $service) '{{.State.ExitCode}}') -ne '0') { throw 'DB did not stop cleanly; refusing physical backup.' }
    }
    foreach ($volume in $source.Values) {
        if (@(Invoke-KiriDocker @('ps','-q','--filter',"volume=$volume")).Count -ne 0) { throw 'A source volume still has a running consumer.' }
    }
    $point = [DateTime]::UtcNow.ToString('o')
    $metadata = @{worktree_commit=$commit; recovery_point_utc=$point; images=$images;
        app_digest=$appDigest; identity_digest=$identityDigest; jwks=$jwks}
    $backupName = "$prefix-encrypt"
    $containerArgs = @('run','--name',$backupName,'-i','--pull','never','--network','none','--user','0:0')
    foreach ($key in $source.Keys) { $containerArgs += AddMount $source[$key] "/snapshot/$key" $true }
    $containerArgs += @('--entrypoint','python',$certImage,'-u','-c',(Runner $archiveHelper))
    $wire = @{mode='backup'; password=$password; env=[Convert]::ToBase64String([IO.File]::ReadAllBytes($envFile)); metadata=$metadata} | ConvertTo-Json -Depth 30 -Compress
    $containers.Add($backupName)
    $wire | & docker --context kiri @containerArgs
    if ($LASTEXITCODE -ne 0) { throw 'Encrypted backup creation failed.' }
    Remove-Variable wire -ErrorAction SilentlyContinue
    Invoke-KiriDocker @('cp',"${backupName}:/tmp/kiri-recovery.enc",$artifact) | Out-Null
    if ((Get-Item -LiteralPath $artifact).Length -lt 100) { throw 'Encrypted backup artifact missing or incomplete.' }
    $sha = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash
    $backupComplete = $true
    Write-Host "PASS: encrypted archive stored locally; SHA256 $sha"
    Start-Source
    $maintenance = $false
    }
    # Reverify live source HTTPS in both modes.
    $deadline = [DateTime]::UtcNow.AddMinutes(3)
    do {
        $status = & curl.exe --noproxy '*' --resolve $mapping --silent --output NUL --write-out '%{http_code}' "$origin/realms/beadit/.well-known/openid-configuration"
        if ($LASTEXITCODE -eq 0 -and $status -eq '200') { break }
        Start-Sleep -Seconds 3
    } while ([DateTime]::UtcNow -lt $deadline)
    if ($LASTEXITCODE -ne 0 -or $status -ne '200') { throw 'Source trusted HTTPS has not recovered; review before restore.' }
    foreach ($httpCheck in @(
        @{Path='/pilot'; Status='200'},
        @{Path='/api/pilot-session'; Status='200'},
        @{Path='/admin/'; Status='404'},
        @{Path='/realms/master/.well-known/openid-configuration'; Status='404'})) {
        $code = & curl.exe --noproxy '*' --resolve $mapping --silent --output NUL --write-out '%{http_code}' "$origin$($httpCheck.Path)"
        if ($LASTEXITCODE -ne 0 -or $code -ne $httpCheck.Status) { throw 'Source HTTPS endpoint regression after maintenance.' }
    }
    if ($resuming) {
        Write-Host 'PASS: running source trusted HTTPS reverified; no additional downtime'
    } else {
        $downtime.Stop()
        $maintenanceSeconds = [Math]::Round($downtime.Elapsed.TotalSeconds)
        $archiveWorktreeCommit = $commit
        Write-Host "PASS: source trusted HTTPS restored; maintenance seconds: $maintenanceSeconds"
    }

    # Start recovery timer at the actual restore from the encrypted host artifact.
    $timer = [Diagnostics.Stopwatch]::StartNew()
    # Successful enumeration avoids treating normal absence as a native error.
    $existingVolumes = @(Invoke-KiriDocker @('volume','ls','--format','{{.Name}}'))
    foreach ($key in @($source.Keys) + @('secrets')) {
        $volume = "$prefix-$key"
        if ($existingVolumes -ccontains $volume) { throw 'Unexpected pre-existing recovery volume.' }
        $created = Invoke-KiriDocker @('volume','create','--label',"beadit.kiri.dr=$runId",$volume)
        if ($created -cne $volume) { throw 'Unexpected recovery volume creation result.' }
        $volumeLabels = (Invoke-KiriDocker @('volume','inspect','--format','{{json .Labels}}',$volume)) | ConvertFrom-Json
        if ($volumeLabels.'beadit.kiri.dr' -cne $runId) { throw 'Unexpected recovery volume ownership label.' }
        $volumes.Add($volume)
        $restored[$key] = $volume
    }
    $restoreName = "$prefix-decrypt"
    $createArgs = @('create','--name',$restoreName,'-i','--pull','never','--network','none','--user','0:0')
    foreach ($key in $restored.Keys) { $createArgs += AddMount $restored[$key] "/restore/$key" $false }
    $createArgs += @('--entrypoint','python',$certImage,'-u','-c',(Runner $archiveHelper))
    Invoke-KiriDocker $createArgs | Out-Null
    $containers.Add($restoreName)
    Invoke-KiriDocker @('cp',$artifact,"${restoreName}:/tmp/kiri-recovery.enc") | Out-Null
    $wire = @{mode='restore';password=$password} | ConvertTo-Json -Compress
    $wire | & docker --context kiri start -ai $restoreName
    if ($LASTEXITCODE -ne 0 -or (Inspect $restoreName '{{.State.ExitCode}}') -ne '0') { throw 'Archive restore failed.' }
    Remove-Variable wire -ErrorAction SilentlyContinue
    if ($resuming) {
        # Use the authenticated archived baseline rather than current live data.
        $metadataMount = AddMount $restored.secrets '/recovery/secrets' $true
        $metadataArgs = @('run','--rm','--pull','never','--network','none','--user','0:0') +
            $metadataMount + @('--entrypoint','python',$certImage,'-u','-c',(Runner $verifyHelper),'metadata')
        $archiveMetadata = ((Invoke-KiriDocker $metadataArgs) -join '') | ConvertFrom-Json
        $archiveWorktreeCommit = $archiveMetadata.worktree_commit
        $point = $archiveMetadata.recovery_point_utc
        $appDigest = $archiveMetadata.app_digest
        $identityDigest = $archiveMetadata.identity_digest
        $images = @{}
        foreach ($service in $names) {
            $id = $archiveMetadata.images.$service
            if ($id -cnotmatch '^sha256:[0-9a-f]{64}$') { throw 'Invalid archived image identity.' }
            if ((Invoke-KiriDocker @('image','inspect','--format','{{.Id}}',$id)) -cne $id) {
                throw 'An exact archived image is unavailable; do not pull a replacement.'
            }
            $images[$service] = $id
        }
        Write-Host 'PASS: authenticated archive baseline and exact existing images verified'
    }
    $appRestore = "$prefix-app"
    $idRestore = "$prefix-identity-db"
    foreach ($db in @(@{Name=$appRestore;Key='app-db';Image=$images.db;Database='beadit'},
                       @{Name=$idRestore;Key='identity-db';Image=$images.'identity-db';Database='keycloak'})) {
        $run = @('run','-d','--name',$db.Name,'--pull','never','--network','none') +
            (AddMount $restored[$db.Key] '/var/lib/postgresql/data' $false) +
            @($db.Image)
        Invoke-KiriDocker $run | Out-Null
        $containers.Add($db.Name)
        Wait-Database $db.Name $db.Database
        if ((Inspect $db.Name '{{.HostConfig.NetworkMode}}') -ne 'none' -or
            (Inspect $db.Name '{{json .HostConfig.PortBindings}}') -notin @('{}','null')) { throw 'Unexpected restore network.' }
    }
    if ((Digest $appRestore 'beadit' $appTables) -cne $appDigest) { throw 'Application snapshot reconciliation failed.' }
    if ((Digest $idRestore 'keycloak' $identityTables) -cne $identityDigest) { throw 'Identity snapshot reconciliation failed.' }
    Write-Host 'PASS: application and identity snapshot row counts and content hashes match'
    $secretMount = AddMount $restored.secrets '/recovery/secrets' $true
    Verify 'application' $images.api "container:$appRestore" $secretMount
    Verify 'identity' $images.api "container:$idRestore" $secretMount
    $certificateMounts = $secretMount + (AddMount $restored.'public-tls' '/recovery/public-tls' $true) +
        (AddMount $restored.acme '/recovery/acme' $true)
    Verify 'certificates' $certImage 'none' $certificateMounts
    # Keycloak shares only the restored DB's network-none namespace. No ingress,
    # original networks, realm import, admin bootstrap, or worker is used.
    $keycloakRestore = "$prefix-keycloak"
    # Parse only two expected lines, never source the dotenv as shell code.
    # Bash removes Windows CRLF explicitly. Values are strictly validated.
    $startIdentity = 'set -eu; pw=; pilotname=; while IFS= read -r line || [[ -n $line ]]; do case $line in IDENTITY_DB_PASSWORD=*) pw=${line#*=}; pw=${pw%$''\r''};; PILOT_PUBLIC_HOST=*) pilotname=${line#*=}; pilotname=${pilotname%$''\r''};; esac; done < /recovery/secrets/deployment.env; [[ $pw =~ ^[0-9a-f]{64}$ ]] && [[ $pilotname =~ ^[a-z0-9][a-z0-9-]*\.duckdns\.org$ ]] || exit 1; export KC_DB=postgres KC_DB_URL=jdbc:postgresql://127.0.0.1:5432/keycloak KC_DB_USERNAME=keycloak_app KC_DB_PASSWORD=$pw KC_HTTP_ENABLED=true KC_HOSTNAME=https://$pilotname:9443; exec /opt/keycloak/bin/kc.sh start'
    $identityRun = @('run','-d','--name',$keycloakRestore,'--pull','never','--network',"container:$idRestore",'--user','0:0') +
       $secretMount + @('--entrypoint','/bin/bash',$images.identity,'-c',$startIdentity)
    Invoke-KiriDocker $identityRun | Out-Null
    $containers.Add($keycloakRestore)
    $until = [DateTime]::UtcNow.AddMinutes(3)
    $jwksVerified = $false
    do {
        $cmd = @('run','--rm','--pull','never','--network',"container:$idRestore",'--user','0:0') +
            $secretMount + @('--entrypoint','python',$images.api,'-u','-c',(Runner $verifyHelper),'jwks')
        $attempt = Invoke-KiriDockerAttempt $cmd
        if ($attempt.ExitCode -eq 0) { $attempt.Output | Write-Host; $jwksVerified = $true; break }
        Start-Sleep -Seconds 5
    } while ([DateTime]::UtcNow -lt $until)
    if (-not $jwksVerified) { throw 'Restored Keycloak signing JWKS verification failed.' }
    $timer.Stop()
    $recoveryComplete = $true
    Write-Host "PASS: isolated recovery checks; restore validation seconds: $([Math]::Round($timer.Elapsed.TotalSeconds))"
    Write-Host "Recovery point UTC: $point"
    Write-Host "Encrypted archive path (keep private): $artifact"
    Write-Host 'Copy encrypted archive to a separate owner-controlled offline drive; retain passphrase separately.'
}
finally {
    # Resume ONLY the known source services if a failure interrupted maintenance.
    if ($maintenance) {
        try { Start-Source; Write-Host 'Source stack restart requested successfully.' }
        catch { Write-Warning 'Source automatic restart incomplete. Follow the source restart procedure; never remove volumes.' }
    }
    # Remove only the randomized, explicitly created disposable resources.
    for ($i=$containers.Count-1; $i -ge 0; $i--) {
        $attempt = Invoke-KiriDockerAttempt @('rm','-f',$containers[$i])
        if ($attempt.ExitCode -ne 0) { $cleanupOk = $false }
    }
    foreach ($volume in $volumes) {
        $attempt = Invoke-KiriDockerAttempt @('volume','rm',$volume)
        if ($attempt.ExitCode -ne 0) { $cleanupOk = $false }
    }
    if ($first) { $first.Dispose() }
    if ($second) { $second.Dispose() }
    Remove-Variable password,confirmation,first,second,lines,wire -ErrorAction SilentlyContinue
    if ($cleanupOk) { Write-Host 'PASS: disposable recovery resources removed (encrypted backup retained)' }
    else { Write-Warning "Review disposable cleanup for prefix $prefix; do not prune or remove source volumes." }
    if ($backupComplete -and $recoveryComplete -and $cleanupOk) {
        $evidence = [ordered]@{
            result='PASS'; scope='isolated-synthetic-kiri-recovery'; worktree_commit=$archiveWorktreeCommit
            validation_worktree_commit=$commit; resumed_existing_archive=$resuming
            recovery_point_utc=$point; archive_sha256=$sha
            source_maintenance_seconds=$maintenanceSeconds
            restore_validation_seconds=[Math]::Round($timer.Elapsed.TotalSeconds)
            app_table_digests_matched=$appTables.Count; identity_table_digests_matched=$identityTables.Count
            forced_rls_and_two_tenant_isolation=$true; field_recovery_and_negative_checks=$true
            identity_role_and_jwks=$true; certificate_key_and_acme=$true
            disposable_cleanup=$true; trusted_source_https=$true
            offline_copy_verified=$false
        }
        $evidenceName = if ($resuming) { "recovery-evidence-$runId.json" } else { 'recovery-evidence.json' }
        $evidence | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $folder $evidenceName) -Encoding UTF8
        Write-Host 'KIRI HTTPS BACKUP AND ISOLATED RECOVERY VALIDATION PASSED' -ForegroundColor Green
        $evidence | ConvertTo-Json
    }
    else { Write-Warning 'Recovery gate NOT complete; retain encrypted artifact if created and review failure.' }
}
