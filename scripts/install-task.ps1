$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Runner = Join-Path $PSScriptRoot "run-fetcher.ps1"

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Runner`""

$trigger = New-ScheduledTaskTrigger `
    -Once -At (Get-Date).AddMinutes(2) `
    -RepetitionInterval (New-TimeSpan -Hours 4) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName "DealsFetcher" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Deals price tracker: fetch prices every 4 hours" `
    -Force | Out-Null

Write-Host "Scheduled task DealsFetcher installed (every 4 hours)."

$retryScript = Join-Path $PSScriptRoot "retry-if-error.ps1"
$retryAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$retryScript`""
$retryTrigger = New-ScheduledTaskTrigger `
    -Once -At (Get-Date).AddMinutes(5) `
    -RepetitionInterval (New-TimeSpan -Minutes 30) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

Register-ScheduledTask `
    -TaskName "DealsRetry" `
    -Action $retryAction `
    -Trigger $retryTrigger `
    -Settings $settings `
    -Description "Deals: retry after captcha/error every 30 minutes" `
    -Force | Out-Null

Write-Host "Scheduled task DealsRetry installed (every 30 minutes, only on error)."

$requestScript = Join-Path $PSScriptRoot "run-if-requested.ps1"
$requestAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$requestScript`""
$requestTrigger = New-ScheduledTaskTrigger `
    -Once -At (Get-Date).AddMinutes(1) `
    -RepetitionInterval (New-TimeSpan -Minutes 5) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

Register-ScheduledTask `
    -TaskName "DealsRequests" `
    -Action $requestAction `
    -Trigger $requestTrigger `
    -Settings $settings `
    -Description "Deals: run the fetcher when the web dashboard asks for an immediate check" `
    -Force | Out-Null

Write-Host "Scheduled task DealsRequests installed (checks the API every 5 minutes)."

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "DealsStatus.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ProjectRoot\ui\status.ps1`""
$shortcut.WorkingDirectory = $ProjectRoot
$shortcut.Description = "Deals tracker status window"
$shortcut.Save()

Write-Host "Startup shortcut installed: $shortcutPath"
