# Pure response parser: never output response bodies or credential-bearing URLs.
# Windows PowerShell can return byte[] for non-HTML HTTP response content.
function Get-KiriDuckDnsResult {
    param([AllowNull()][object]$Content)
    if ($Content -is [byte[]]) {
        $value = [Text.Encoding]::UTF8.GetString($Content)
    } elseif ($Content -is [string]) {
        $value = $Content
    } else {
        return 'Unexpected'
    }
    $value = $value.Trim()
    if ($value -ceq 'OK') { return 'Accepted' }
    if ($value -ceq 'KO') { return 'Rejected' }
    return 'Unexpected'
}
