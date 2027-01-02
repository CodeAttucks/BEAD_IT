$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'kiri-duckdns-response.ps1')
# Parse the actual entrypoint without running a live DNS request.
$tokens = $null
$errors = $null
[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'set-kiri-duckdns-challenge.ps1'), [ref]$tokens, [ref]$errors) | Out-Null
if ($errors.Count -ne 0) { throw 'DuckDNS helper parse failed.' }
$cases = @(
    @{ Body = "OK`n"; Expected = 'Accepted' },
    @{ Body = [Text.Encoding]::UTF8.GetBytes("OK`r`n"); Expected = 'Accepted' },
    @{ Body = 'KO'; Expected = 'Rejected' },
    @{ Body = [Text.Encoding]::UTF8.GetBytes("KO`n"); Expected = 'Rejected' },
    @{ Body = $null; Expected = 'Unexpected' },
    @{ Body = 'ok'; Expected = 'Unexpected' },
    @{ Body = '<html>unexpected</html>'; Expected = 'Unexpected' },
    @{ Body = [byte[]]@(); Expected = 'Unexpected' }
)
foreach ($case in $cases) {
    $actual = Get-KiriDuckDnsResult -Content $case.Body
    if ($actual -ne $case.Expected) {
        throw 'DuckDNS response normalization regression failed.'
    }
}
Write-Host 'PASS: 8 DuckDNS response normalization tests'
