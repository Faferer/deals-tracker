$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $ProjectRoot "config.json"
$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir "retry.log"

function Write-Log([string]$message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

$cfg = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$status = Invoke-RestMethod -Uri "$($cfg.apiUrl)/api/status" -TimeoutSec 5

if ($status.agent.state -ne "error") { exit 0 }
if ([int]$status.counts.due -eq 0) { exit 0 }

$seen = [datetime]::ParseExact(
    $status.agent.last_seen,
    "yyyy-MM-dd HH:mm:ss",
    $null,
    [System.Globalization.DateTimeStyles]::AssumeUniversal
)
if (((Get-Date).ToUniversalTime() - $seen).TotalHours -gt 2) {
    Write-Log "error is older than 2h, waiting for the 4h task"
    exit 0
}

Write-Log "retrying after error"
& (Join-Path $PSScriptRoot "run-fetcher.ps1")
exit $LASTEXITCODE
