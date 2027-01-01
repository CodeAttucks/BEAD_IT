# Run in a separate PowerShell window while Certbot waits for DNS validation.
# Only use a dedicated hostname you own; DuckDNS TXT updates affect subdomains.
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.duckdns\.org$')]
    [string]$Hostname,
    [Parameter(Mandatory=$true, ParameterSetName='Set')]
    [ValidatePattern('^[A-Za-z0-9_-]{20,128}$')]
    [string]$Challenge,
    [Parameter(Mandatory=$true, ParameterSetName='Clear')]
    [switch]$Clear
)
$ErrorActionPreference = 'Stop'
$Hostname = $Hostname.ToLowerInvariant()
$label = $Hostname.Substring(0, $Hostname.Length - '.duckdns.org'.Length)
$secret = Read-Host 'Enter your DuckDNS account token (not a pilot password)' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    if ([string]::IsNullOrWhiteSpace($token)) { throw 'Missing token' }
    $query = 'domains=' + [Uri]::EscapeDataString($label) + '&token=' + [Uri]::EscapeDataString($token)
    if ($Clear) { $query += '&txt=&clear=true' }
    else { $query += '&txt=' + [Uri]::EscapeDataString($Challenge) }
    # Avoid echoing the URI: it contains an account-scoped credential.
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri ('https://www.duckdns.org/update?' + $query) -MaximumRedirection 0 -ErrorAction Stop
        if ($response.Content.Trim() -ne 'OK') { throw 'DNS provider rejected the update' }
    } catch { throw 'DuckDNS TXT update failed; check token/label privately. No request URL logged.' }
    Write-Host 'DuckDNS TXT update accepted. Verify propagation before continuing Certbot.'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secret.Dispose()
    Remove-Variable token,query -ErrorAction SilentlyContinue
}
