function Get-DealsConfig {
    param([Parameter(Mandatory = $true)][string]$ProjectRoot)

    $ConfigPath = Join-Path $ProjectRoot "config.json"
    if (-not (Test-Path $ConfigPath)) {
        throw "Не найден $ConfigPath. Скопируй config.example.json в config.json и заполни apiUrl/apiKey."
    }
    return (Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Find-DealsChrome {
    param([string]$Configured)

    if ($Configured) {
        $expanded = [Environment]::ExpandEnvironmentVariables($Configured)
        if (Test-Path $expanded) { return $expanded }
        throw "chromeExe из config.json не найден: $expanded"
    }

    $candidates = @()
    if ($env:ProgramFiles) {
        $candidates += (Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe")
    }
    if (${env:ProgramFiles(x86)}) {
        $candidates += (Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe")
    }
    if ($env:LOCALAPPDATA) {
        $candidates += (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe")
    }

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    throw "chrome.exe не найден. Укажи полный путь в config.json -> chromeExe."
}

function Get-DealsChromeProfile {
    param([string]$Configured)

    if ($Configured) {
        return [Environment]::ExpandEnvironmentVariables($Configured)
    }
    return (Join-Path $env:USERPROFILE ".agent-browser\profiles\real-deals")
}

function Close-DealsChrome {
    param([Parameter(Mandatory = $true)][string]$ProfileDir)

    $pattern = "*" + $ProfileDir + "*"
    $targets = Get-CimInstance Win32_Process |
        Where-Object { $_.Name -eq "chrome.exe" -and $_.CommandLine -like $pattern }
    foreach ($target in $targets) {
        Stop-Process -Id $target.ProcessId -Force -ErrorAction SilentlyContinue
    }
}
