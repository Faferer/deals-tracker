$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ("fetcher-" + (Get-Date -Format "yyyy-MM-dd") + ".log")
$OwnedFlag = Join-Path $LogDir "chrome-owned.flag"

function Write-Log([string]$message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Test-Cdp {
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:9222/json/version" -TimeoutSec 2 | Out-Null
        return $true
    } catch {
        return $false
    }
}

. (Join-Path $PSScriptRoot "common.ps1")

Write-Log "run-fetcher start"

try {
    $cfg = Get-DealsConfig -ProjectRoot $ProjectRoot
    $chromeExe = Find-DealsChrome -Configured $cfg.chromeExe
    $profileDir = Get-DealsChromeProfile -Configured $cfg.chromeProfile
} catch {
    Write-Log "config error: $($_.Exception.Message)"
    exit 4
}

if (-not (Test-Cdp)) {
    Write-Log "CDP is down, starting real-deals Chrome"
    $chromeArgs = @(
        "--remote-debugging-port=9222",
        "--user-data-dir=$profileDir",
        "--no-first-run",
        "--no-default-browser-check",
        "https://www.ozon.ru/"
    )
    Start-Process -FilePath $chromeExe -ArgumentList $chromeArgs | Out-Null
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 1000
        if (Test-Cdp) { break }
    }
    if (Test-Cdp) {
        Set-Content -Path $OwnedFlag -Value "1" -Encoding ASCII
    }
}

if (-not (Test-Cdp)) {
    Write-Log "CDP still down, abort"
    exit 3
}

$node = (Get-Command node.exe -ErrorAction Stop).Source
$script = Join-Path $ProjectRoot "fetcher\fetch.js"

Write-Log "node $script"
$output = & $node $script 2>&1
$output | ForEach-Object {
    Add-Content -Path $LogFile -Value $_ -Encoding UTF8
}
$code = $LASTEXITCODE
Write-Log "run-fetcher exit $code"

# Chrome started by the fetcher is closed after a clean run. On an error it is
# left open so the user can solve a captcha; the next clean run closes it.
if ($code -eq 0 -and (Test-Path $OwnedFlag)) {
    Write-Log "clean run, closing Chrome started by fetcher"
    Close-DealsChrome -ProfileDir $profileDir
    Remove-Item -Path $OwnedFlag -Force -ErrorAction SilentlyContinue
}

# If the user closed Chrome manually, the ownership flag is stale.
if ((Test-Path $OwnedFlag) -and -not (Test-Cdp)) {
    Write-Log "Chrome is gone, removing stale ownership flag"
    Remove-Item -Path $OwnedFlag -Force -ErrorAction SilentlyContinue
}

Write-Log "run-fetcher final exit $code"
exit $code
