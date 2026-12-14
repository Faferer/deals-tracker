Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName WindowsBase

$ProjectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $ProjectRoot "scripts\common.ps1")

try {
    $cfg = Get-DealsConfig -ProjectRoot $ProjectRoot
} catch {
    $cfg = $null
}
$ApiBase = if ($cfg -and $cfg.apiUrl) { [string]$cfg.apiUrl } else { "http://192.168.0.52:8096" }
$ApiKey = if ($cfg) { [string]$cfg.apiKey } else { "" }
$StatusUrl = "$ApiBase/api/status"
$Headers = @{ "X-API-Key" = $ApiKey }

try {
    $ChromeExe = Find-DealsChrome -Configured $cfg.chromeExe
} catch {
    $ChromeExe = "chrome.exe"
}
$ChromeProfile = Get-DealsChromeProfile -Configured $cfg.chromeProfile
$script:actionUrl = $null
$script:visible = $false
$script:idleSince = Get-Date
$script:lastCheckRequest = $null

[xml]$xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Deals Tracker" Width="400" Height="300"
        WindowStartupLocation="Manual" ResizeMode="NoResize"
        Topmost="True" Background="#11151c" Foreground="#e6edf3"
        FontFamily="Segoe UI" ShowInTaskbar="True">
  <Grid Margin="14">
    <Grid.RowDefinitions>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="Auto"/>
      <RowDefinition Height="*"/>
      <RowDefinition Height="Auto"/>
    </Grid.RowDefinitions>

    <StackPanel Grid.Row="0" Orientation="Horizontal">
      <Ellipse x:Name="Dot" Width="10" Height="10" Fill="#8b949e" VerticalAlignment="Center"/>
      <TextBlock x:Name="StatusText" Text="ПОДКЛЮЧЕНИЕ" Margin="8,0,0,0"
                 FontSize="16" FontWeight="SemiBold"/>
      <TextBlock x:Name="TimeText" Text="" Margin="12,3,0,0"
                 FontSize="11" Foreground="#8b949e"/>
    </StackPanel>

    <TextBlock x:Name="CurrentText" Grid.Row="1" Text="—"
               Margin="0,10,0,0" FontSize="12" TextWrapping="Wrap"
               Foreground="#c9d1d9"/>

    <StackPanel x:Name="ActionPanel" Grid.Row="2" Orientation="Horizontal"
                Margin="0,6,0,0" Visibility="Collapsed">
      <Button x:Name="ActionBtn" Content="Открыть страницу" Height="24"
              Padding="8,0" Background="#3a2a12" Foreground="#f0c674"
              BorderBrush="#5c4318"/>
      <TextBlock x:Name="ActionText" Text="нужно пройти капчу"
                 Margin="8,4,0,0" FontSize="11" Foreground="#8b949e"
                 TextTrimming="CharacterEllipsis" MaxWidth="220"/>
    </StackPanel>

    <TextBlock x:Name="LastRunText" Grid.Row="3" Text="последний запуск: —"
               Margin="0,8,0,0" FontSize="11" Foreground="#8b949e"
               TextWrapping="Wrap"/>

    <TextBlock x:Name="NextText" Grid.Row="4" Text="следующая проверка: —"
               Margin="0,4,0,0" FontSize="11" Foreground="#8b949e"/>

    <TextBlock x:Name="StatsText" Grid.Row="5" Text=""
               Margin="0,4,0,0" FontSize="11" Foreground="#8b949e"
               TextWrapping="Wrap"/>

    <TextBlock x:Name="ChromeText" Grid.Row="6" Text=""
               Margin="0,4,0,0" FontSize="11" Foreground="#8b949e"
               VerticalAlignment="Bottom"/>

    <StackPanel Grid.Row="7" Orientation="Horizontal" HorizontalAlignment="Right"
                Margin="0,10,0,0">
      <Button x:Name="GraphBtn" Content="График" Width="62" Height="24"
              Margin="0,0,6,0" Background="#21262d" Foreground="#e6edf3"
              BorderBrush="#30363d"/>
      <Button x:Name="CheckBtn" Content="Проверить" Width="78" Height="24"
              Margin="0,0,6,0" Background="#1f3a2a" Foreground="#7ee787"
              BorderBrush="#2d5a3d"/>
      <Button x:Name="OpenBtn" Content="API" Width="48" Height="24"
              Margin="0,0,6,0" Background="#21262d" Foreground="#e6edf3"
              BorderBrush="#30363d"/>
      <Button x:Name="CloseBtn" Content="Закрыть" Width="70" Height="24"
              Background="#21262d" Foreground="#e6edf3" BorderBrush="#30363d"/>
    </StackPanel>
  </Grid>
</Window>
"@

$reader = New-Object System.Xml.XmlNodeReader $xaml
$window = [Windows.Markup.XamlReader]::Load($reader)
$app = New-Object System.Windows.Application
$app.ShutdownMode = [System.Windows.ShutdownMode]::OnExplicitShutdown

$dot = $window.FindName("Dot")
$statusText = $window.FindName("StatusText")
$timeText = $window.FindName("TimeText")
$currentText = $window.FindName("CurrentText")
$actionPanel = $window.FindName("ActionPanel")
$actionText = $window.FindName("ActionText")
$lastRunText = $window.FindName("LastRunText")
$nextText = $window.FindName("NextText")
$statsText = $window.FindName("StatsText")
$chromeText = $window.FindName("ChromeText")

$workArea = [System.Windows.SystemParameters]::WorkArea
$window.Left = $workArea.Right - $window.Width - 20
$window.Top = $workArea.Bottom - $window.Height - 20

function Format-Time([string]$value) {
    if ([string]::IsNullOrWhiteSpace($value)) { return "—" }
    try {
        $parsed = [datetime]::ParseExact(
            $value, "yyyy-MM-dd HH:mm:ss", $null,
            [System.Globalization.DateTimeStyles]::AssumeUniversal
        )
        return $parsed.ToLocalTime().ToString("HH:mm")
    } catch {
        return $value
    }
}

function Set-State([string]$label, [string]$color) {
    $dot.Fill = [System.Windows.Media.BrushConverter]::new().ConvertFromString($color)
    $statusText.Text = $label
}

function Show-Window {
    if (-not $script:visible) {
        $window.Show()
        $window.Activate()
        $script:visible = $true
    }
}

function Hide-Window {
    if ($script:visible) {
        $window.Hide()
        $script:visible = $false
    }
}

function Handle-CheckRequest($status) {
    if (-not $status.agent.check_requested_at) { return }
    if ($status.agent.state -eq "working") { return }
    if ($status.agent.check_requested_at -eq $script:lastCheckRequest) { return }

    $script:lastCheckRequest = $status.agent.check_requested_at
    try {
        Start-Process "schtasks.exe" -ArgumentList "/run", "/tn", "DealsFetcher" -WindowStyle Hidden
        Invoke-RestMethod -Uri "$ApiBase/api/check-request/ack" -Method Post `
            -Headers $Headers -TimeoutSec 3 | Out-Null
    } catch {
        $script:lastCheckRequest = $null
    }
}

function Update-Status {
    try {
        $response = Invoke-WebRequest -Uri $StatusUrl -TimeoutSec 3 -UseBasicParsing
        $json = [System.Text.Encoding]::UTF8.GetString($response.RawContentStream.ToArray())
        $s = $json | ConvertFrom-Json
    } catch {
        Set-State "СЕРВЕР НЕДОСТУПЕН" "#8b949e"
        $currentText.Text = "проверь LXC 101 / порт 8096"
        $actionPanel.Visibility = "Collapsed"
        $script:actionUrl = $null
        $lastRunText.Text = "последний запуск: —"
        $nextText.Text = "следующая проверка: —"
        $statsText.Text = ""
        $timeText.Text = ""
        $script:idleSince = $null
        Show-Window
        return
    }

    $state = $s.agent.state
    $color = switch ($state) {
        "working" { "#d29922" }
        "error"   { "#f85149" }
        default   { "#3fb950" }
    }
    $label = switch ($state) {
        "working" { "РАБОТАЕТ" }
        "error"   { "ОШИБКА" }
        default   { "ПРОСТОЙ" }
    }
    if ($state -eq "error") {
        if ($s.agent.message -match "TAB_CLOSED") { $label = "ВКЛАДКА ЗАКРЫТА" }
        elseif ($s.agent.message -match "CHROME_CLOSED") { $label = "БРАУЗЕР ЗАКРЫТ" }
    }
    Set-State $label $color
    $timeText.Text = "сервер " + (Format-Time $s.time)

    if ($state -eq "working" -or $state -eq "error") {
        $script:idleSince = $null
        Show-Window
    } else {
        if ($script:idleSince -eq $null) {
            $script:idleSince = Get-Date
        }
        if (((Get-Date) - $script:idleSince).TotalSeconds -ge 15) {
            Hide-Window
        }
    }

    if ($state -eq "error" -and $s.agent.message) {
        $currentText.Text = $s.agent.message
    } elseif ($s.agent.current_product) {
        $currentText.Text = "сейчас: " + $s.agent.current_product
    } elseif ($s.agent.message) {
        $currentText.Text = $s.agent.message
    } else {
        $currentText.Text = "ожидаю следующую проверку"
    }

    $script:actionUrl = $s.agent.action_url
    if ($script:actionUrl) {
        $actionPanel.Visibility = "Visible"
        $actionText.Text = "нужно пройти капчу или открыть страницу"
    } else {
        $actionPanel.Visibility = "Collapsed"
        $actionText.Text = ""
    }

    if ($s.last_run) {
        $run = $s.last_run
        $lastRunText.Text = "последний: " + (Format-Time $run.started_at) +
            " · проверено " + $run.checked + " · ошибок " + $run.errors
    } else {
        $lastRunText.Text = "последний запуск: ещё не было"
    }

    $nextText.Text = "следующая проверка: " + (Format-Time $s.counts.next_due)
    $statsText.Text = "товаров: " + $s.counts.products +
        " · к проверке: " + $s.counts.due +
        " · цен сегодня: " + $s.counts.today_prices

    $chromeMb = 0
    try {
        $sum = 0
        $chromePattern = "*" + $ChromeProfile + "*"
        $dealsChrome = Get-CimInstance Win32_Process |
            Where-Object {
                $_.Name -eq "chrome.exe" -and
                $_.CommandLine -like $chromePattern
            }
        foreach ($proc in $dealsChrome) {
            $p = Get-Process -Id $proc.ProcessId -ErrorAction SilentlyContinue
            if ($p) { $sum += $p.WorkingSet64 }
        }
        $chromeMb = [math]::Round($sum / 1MB)
    } catch { }
    $chromeText.Text = "Chrome (deals): $chromeMb МБ"

    Handle-CheckRequest $s
}

$timer = New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromSeconds(2)
$timer.Add_Tick({ Update-Status })
$timer.Start()

$window.Add_Closed({ $app.Shutdown() })
$window.FindName("CloseBtn").Add_Click({ $window.Close() })
$window.FindName("OpenBtn").Add_Click({ Start-Process "$ApiBase/docs" })
$window.FindName("GraphBtn").Add_Click({ Start-Process "$ApiBase/dashboard" })
$window.FindName("CheckBtn").Add_Click({
    Start-Process "schtasks.exe" -ArgumentList "/run", "/tn", "DealsFetcher" -WindowStyle Hidden
})
$window.FindName("ActionBtn").Add_Click({
    if ($script:actionUrl) {
        Start-Process $ChromeExe -ArgumentList "--remote-debugging-port=9222",
            "--user-data-dir=$ChromeProfile", "--new-window", $script:actionUrl
    }
})

Update-Status
if (-not $script:visible) {
    $window.Show()
    $window.Hide()
}
$app.Run() | Out-Null
