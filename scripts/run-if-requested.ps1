# Runs the fetcher only when the web dashboard requested an out-of-schedule check.
# Registered by install-task.ps1 as the DealsRequests task (every 5 minutes).
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "common.ps1")

$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir "requests.log"

function Write-Log([string]$message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

try {
    $cfg = Get-DealsConfig -ProjectRoot $ProjectRoot
    $headers = @{ "X-API-Key" = $cfg.apiKey }
    $status = Invoke-RestMethod -Uri "$($cfg.apiUrl)/api/status" -TimeoutSec 5

    if ($status.agent.state -eq "working") { exit 0 }
    if (-not $status.agent.check_requested_at) { exit 0 }

    $requested = [datetime]::ParseExact(
        $status.agent.check_requested_at,
        "yyyy-MM-dd HH:mm:ss",
        $null,
        [System.Globalization.DateTimeStyles]::AssumeUniversal
    )
    $ageMinutes = ((Get-Date).ToUniversalTime() - $requested).TotalMinutes
    if ($ageMinutes -gt 60) {
        Write-Log "stale check request ($([math]::Round($ageMinutes)) min), acknowledging"
        Invoke-RestMethod -Uri "$($cfg.apiUrl)/api/check-request/ack" -Method Post `
            -Headers $headers -TimeoutSec 5 | Out-Null
        exit 0
    }

    Write-Log "check requested from dashboard"
    Invoke-RestMethod -Uri "$($cfg.apiUrl)/api/check-request/ack" -Method Post `
        -Headers $headers -TimeoutSec 5 | Out-Null
    & (Join-Path $PSScriptRoot "run-fetcher.ps1")
    exit $LASTEXITCODE
} catch {
    Write-Log "request check failed: $($_.Exception.Message)"
    exit 1
}
