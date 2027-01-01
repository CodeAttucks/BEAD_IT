# Run in a separate PowerShell window while Certbot waits for DNS validation.
# Only use a dedicated hostname you own; DuckDNS TXT updates affect subdomains.
param(
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.duckdns\.org$')]
    [string]$Hostname,
    [Parameter(Mandatory=$true, ParameterSetName='Set')]
    [ValidatePattern('^[A-Za-z0-9_-]{43}$')]
    [string]$Challenge,
    [Parameter(Mandatory=$true, ParameterSetName='Clear')]
    [switch]$Clear
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'kiri-duckdns-response.ps1')
$Hostname = $Hostname.ToLowerInvariant()
$label = $Hostname.Substring(0, $Hostname.Length - '.duckdns.org'.Length)
$secret = Read-Host 'Enter your DuckDNS account token (not a pilot password)' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
$oldTls = [Net.ServicePointManager]::SecurityProtocol
try {
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim()
    if ([string]::IsNullOrWhiteSpace($token)) { throw 'Missing token' }
    $query = 'domains=' + [Uri]::EscapeDataString($label) + '&token=' + [Uri]::EscapeDataString($token)
    if ($Clear) { $query += '&txt=&clear=true' }
    else { $query += '&txt=' + [Uri]::EscapeDataString($Challenge) }
    # Avoid echoing the URI: it contains an account-scoped credential.
    try {
        # Windows PowerShell 5.1 may default to an obsolete TLS protocol.
        # Scope the TLS 1.2 selection to this request and restore it below.
        if ($PSVersionTable.PSVersion.Major -lt 6) {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        }
        $response = Invoke-WebRequest -UseBasicParsing -Uri ('https://www.duckdns.org/update?' + $query) -MaximumRedirection 0 -ErrorAction Stop
    } catch {
        # Never display the exception text: it may include the credential URL.
        throw 'DuckDNS HTTPS request failed; check network/TLS privately. No request URL logged.'
    }
    if ([int]$response.StatusCode -ne 200) { throw 'DuckDNS returned an unexpected HTTP status.' }
    $result = Get-KiriDuckDnsResult -Content $response.Content
    if ($result -eq 'Rejected') { throw 'DuckDNS rejected the update; check the rotated token and owned label privately.' }
    if ($result -ne 'Accepted') { throw 'DuckDNS returned an unrecognized response. Verify TXT DNS before retrying.' }
    Write-Host 'DuckDNS TXT update accepted. Verify propagation before continuing Certbot.'
} finally {
    if ($PSVersionTable.PSVersion.Major -lt 6) {
        [Net.ServicePointManager]::SecurityProtocol = $oldTls
    }
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secret.Dispose()
    Remove-Variable token,query -ErrorAction SilentlyContinue
}
