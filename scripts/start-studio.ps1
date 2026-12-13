# Run the workspace's Main booth with its own production database and a built frontend.
[CmdletBinding()]
param([switch] $NoBrowser)

. (Join-Path $PSScriptRoot 'lib\common.ps1')
$script:InstanceRoot = Join-Path $script:AppRoot '.local\Main'
$nodeDir = Join-Path $script:AppRoot '.local\Sandbox\tools\node24'
$config = Join-Path $script:InstanceRoot 'config'
$logs = Join-Path $script:InstanceRoot 'data\logs'
$recordPath = Join-Path $script:InstanceRoot 'data\run\main-processes.json'
$envFile = Join-Path $config 'photobooth.env'
$password = Join-Path $config 'admin-password.txt'
$frontend = Join-Path $script:AppRoot 'frontend'
$dist = Join-Path $script:InstanceRoot 'frontend-dist'
$studioUrl = 'http://127.0.0.1:8121'
$intent = @('--env-file', $envFile, '--expect-root', $script:InstanceRoot, '--expect-profile', 'prod')

function Open-Studio {
    if (-not $NoBrowser) {
        $launcher = [IO.File]::ReadAllText((Join-Path $config 'runtime\launcher.token')).Trim()
        for ($attempt = 1; $attempt -le 5; $attempt++) {
            try {
                Invoke-WebRequest -Uri "$studioUrl/kiosk/pairing-code/rotate" -Method Post `
                    -Headers @{ 'X-Photobooth-Launcher' = $launcher } -UseBasicParsing | Out-Null
                break
            } catch {
                if ($attempt -eq 5 -or -not $_.Exception.Response -or
                    [int]$_.Exception.Response.StatusCode -ne 429) { throw }
                Start-Sleep -Milliseconds 1100
            }
        }
        $code = [IO.File]::ReadAllText((Join-Path $config 'runtime\pairing.code')).Trim()
        Start-Process "$studioUrl/kiosk/pair?code=$([uri]::EscapeDataString($code))"
    }
    Write-Host ''
    Write-Host 'APOE PHOTOBOOTH READY' -ForegroundColor Green
    Write-Host "  Studio : $studioUrl/"
    Write-Host "  Booth  : $studioUrl/booth"
    Write-Host "  Admin  : $studioUrl/admin (user: admin)"
    Write-Host "  Password file: $password"
    if (Test-Path -LiteralPath (Join-Path $config 'google-drive.json')) {
        Write-Host '  QR delivery: Google Drive'
    } else {
        Write-Host '  QR delivery: Wi-Fi. Run CONNECT-GOOGLE-DRIVE.cmd to connect Google Drive.'
    }
}

Write-Host 'Starting APOE Photobooth...'
Clear-PhotoboothEnvironment
if (Test-Path -LiteralPath $recordPath) {
    $record = [IO.File]::ReadAllText($recordPath) | ConvertFrom-Json
    if ($record.instance -ne 'main') { throw 'Unexpected studio process record.' }
    $alive = @($record.processes | Where-Object { Test-SameProcess -Id $_.pid -StartTime $_.start_time })
    if ($alive.Count) {
        Wait-HttpOk -Url "$studioUrl/api/health" -TimeoutSeconds 10
        Open-Studio
        return
    }
    Save-ProcessRecord -Path $recordPath -Entries @() -Instance 'main'
}
foreach ($port in 8121, 8123) {
    if (-not (Test-PortFree -Port $port)) { throw "Port $port is busy. Stop the other booth first." }
}

$node = Join-Path $nodeDir 'node.exe'
$vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
$venv = Join-Path $script:AppRoot 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $node) -or -not (Test-Path $vite) -or -not (Test-Path $venv)) {
    & (Join-Path $PSScriptRoot 'setup-local.ps1')
}
$python = Get-VenvPython
$env:Path = "$nodeDir;" + $env:Path
$env:PHOTOBOOTH_INSTANCE = 'main'
$dist = Assert-PlainPath -Path $dist
if (-not (Test-PathInside -Path $dist -Folder $script:InstanceRoot)) {
    throw 'The frontend build folder must be inside the workspace Main instance.'
}
Invoke-Native $node @($vite, 'build', '--outDir', $dist, '--emptyOutDir') $frontend

New-Item -ItemType Directory -Force -Path $config, $logs | Out-Null
if (-not (Test-Path $envFile)) {
    Invoke-Native $python @('-m', 'photobooth', 'init-env', '--instance', 'main', '--profile', 'prod',
        '--instance-root', $script:InstanceRoot, '--frontend-dist', $dist, '--output', $envFile)
}
if (-not (Select-String -LiteralPath $envFile -Pattern '^\s*(?:export\s+)?PHOTOBOOTH_ALLOW_SHORT_ADMIN_PASSWORD\s*=' -Quiet)) {
    [IO.File]::AppendAllText($envFile, "`r`nPHOTOBOOTH_ALLOW_SHORT_ADMIN_PASSWORD=true`r`n")
}
& $python -m photobooth db-check @intent
$revisionStatus = $LASTEXITCODE
if ($revisionStatus -eq 3) {
    Invoke-Native $python (@('-m', 'photobooth', 'backup') + $intent)
}
if ($revisionStatus -in 3, 4) {
    Invoke-Native $python (@('-m', 'photobooth', 'db-upgrade') + $intent)
} elseif ($revisionStatus -ne 0) {
    throw 'Could not verify the Main database.'
}
$previousPassword = Join-Path $script:AppRoot '.local\Sandbox\config\admin-password.txt'
if (-not (Test-Path $password) -and (Test-Path $previousPassword)) {
    $previousValue = [IO.File]::ReadAllText($previousPassword).TrimEnd([char[]]"`r`n")
    if ($previousValue.Length -ge 4 -and $previousValue.Length -le 256 -and
        $previousValue -notmatch '[\r\n]') {
        [IO.File]::Copy($previousPassword, $password)
    }
}
Invoke-Native $python (@('-m', 'photobooth', 'admin-set-password',
    '--use-or-create-password-file', $password) + $intent)

Invoke-TrackedStartup -RecordPath $recordPath -Instance 'main' -Body {
    param($start)
    $null = & $start 'backend' '-m photobooth serve --env-file' $python `
        @('-m', 'photobooth', 'serve', '--env-file', "`"$envFile`"", '--expect-root',
            "`"$($script:InstanceRoot)`"", '--expect-profile', 'prod') `
        $script:AppRoot (Join-Path $logs 'backend-console.out.log') (Join-Path $logs 'backend-console.err.log')
    Wait-HttpOk -Url "$studioUrl/api/health" -TimeoutSeconds 60
    Wait-HttpOk -Url "$studioUrl/" -TimeoutSeconds 10
}
Open-Studio
