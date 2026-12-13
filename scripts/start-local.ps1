# Start the Sandbox instance: backend (kiosk 127.0.0.1:8111 + delivery 0.0.0.0:8113) and Vite dev UI
# (127.0.0.1:5191), then pair this browser as the kiosk. Never touches Main.
#   -NoBrowser   start only; print how to pair
#   -PairOnly    rotate the pairing code and open the pairing URL for an already-running Sandbox
[CmdletBinding()]
param([switch] $NoBrowser, [switch] $PairOnly)

. (Join-Path $PSScriptRoot 'lib\common.ps1')
$script:InstanceRoot = Join-Path $script:AppRoot '.local\Sandbox'
$script:ProjectRoot = Split-Path -Parent $script:InstanceRoot
New-Item -ItemType Directory -Force -Path $script:InstanceRoot | Out-Null
$Host.UI.RawUI.WindowTitle = 'APOE PHOTOBOOTH'

$kioskPort = 8111
$uiPort = 5191
$deliveryPort = 8113
$studioUrl = "http://127.0.0.1:$uiPort"
$runDir = Join-Path $script:InstanceRoot 'data\run'
$pidFile = Join-Path $runDir 'local-processes.json'
$logsDir = Join-Path $script:InstanceRoot 'data\logs'
$envFile = Join-Path $script:InstanceRoot 'config\photobooth.env'
$adminPasswordFile = Join-Path $script:InstanceRoot 'config\admin-password.txt'
$pairingFile = Join-Path $script:InstanceRoot 'config\runtime\pairing.code'
$launcherFile = Join-Path $script:InstanceRoot 'config\runtime\launcher.token'

function Show-StudioLinks {
    Write-Host ''
    Write-Host 'APOE PHOTOBOOTH READY' -ForegroundColor Green
    Write-Host "  Open studio : $studioUrl/" -ForegroundColor Cyan
    Write-Host "  Take photos : $studioUrl/booth"
    Write-Host "  Admin       : $studioUrl/admin"
    Write-Host '  Admin user  : admin'
    Write-Host "  Password    : $adminPasswordFile"
    if ($NoBrowser) { Write-Host 'Run START-WEB-APP.cmd to open and pair your browser.' }
    Write-Host '  Stop        : STOP-WEB-APP.cmd'
    Write-Host ''
}

function Open-Pairing {
    if ($NoBrowser) { return }
    $rotated = $false
    for ($i = 0; $i -lt 5 -and -not $rotated; $i++) {
        try {
            $launcher = [System.IO.File]::ReadAllText($launcherFile).Trim()
            Invoke-WebRequest -Uri "http://127.0.0.1:$kioskPort/kiosk/pairing-code/rotate" -Method Post `
                -Headers @{ 'X-Photobooth-Launcher' = $launcher } -UseBasicParsing | Out-Null
            $rotated = $true
        }
        catch {
            Start-Sleep -Milliseconds 1100
        }
    }
    if (-not $rotated) { throw 'Could not rotate pairing code (is Sandbox running?)' }
    $code = [System.IO.File]::ReadAllText($pairingFile).Trim()
    $url = "$studioUrl/kiosk/pair?code=$([uri]::EscapeDataString($code))"
    Start-Process $url
}

if ($PairOnly) {
    Open-Pairing
    Show-StudioLinks
    return
}

Write-Host 'Starting APOE Photobooth. Wait for the studio to open in your browser.'
if (-not (Test-Path (Join-Path $script:InstanceRoot 'tools\node24\node.exe')) -or
    -not (Test-Path (Join-Path $script:AppRoot 'backend\.venv\Scripts\python.exe')) -or
    -not (Test-Path (Join-Path $script:AppRoot 'frontend\node_modules\vite\bin\vite.js'))) {
    & (Join-Path $PSScriptRoot 'setup-local.ps1')
}
Clear-PhotoboothEnvironment
[void](Use-Node24)
$python = Get-VenvPython
New-Item -ItemType Directory -Force -Path $runDir, $logsDir | Out-Null

if (Test-Path $pidFile) {
    $record = [IO.File]::ReadAllText($pidFile) | ConvertFrom-Json
    $alive = @($record.processes | Where-Object { Test-SameProcess -Id $_.pid -StartTime $_.start_time })
    if ($alive.Count -eq 2) {
        Wait-HttpOk -Url "$studioUrl/api/health" -TimeoutSeconds 5
        Open-Pairing
        Show-StudioLinks
        return
    }
    if ($alive.Count) { throw 'Part of the studio is still running. Open STOP-WEB-APP.cmd, then start again.' }
    Save-ProcessRecord -Path $pidFile -Entries @()

}
foreach ($port in $kioskPort, $deliveryPort, $uiPort) {
    if (-not (Test-PortFree -Port $port)) { throw "Port $port is busy; Sandbox not started" }
}

$intent = @('--expect-root', $script:InstanceRoot, '--expect-profile', 'dev')
if (-not (Test-Path $envFile)) {
    Invoke-Native $python @('-m', 'photobooth', 'init-env', '--instance', 'sandbox', '--profile', 'dev',
        '--instance-root', $script:InstanceRoot, '--output', $envFile)
}
Invoke-Native $python (@('-m', 'photobooth', 'db-upgrade', '--env-file', $envFile) + $intent)

Invoke-Native $python (@('-m', 'photobooth', 'admin-set-password', '--env-file', $envFile,
    '--use-or-create-password-file', $adminPasswordFile) + $intent)
$commit = 'local-workspace'
$env:PHOTOBOOTH_GIT_COMMIT = $commit
$env:PHOTOBOOTH_INSTANCE = 'sandbox'
$env:PHOTOBOOTH_KIOSK_PORT = "$kioskPort"

$frontend = Join-Path $script:AppRoot 'frontend'
$viteJs = Join-Path $frontend 'node_modules\vite\bin\vite.js'
$node = Join-Path $script:InstanceRoot 'tools\node24\node.exe'

Invoke-TrackedStartup -RecordPath $pidFile -Commit $commit -Body {
    param($start)
    $script:backend = & $start 'backend' '-m photobooth serve --env-file' $python `
        (@('-m', 'photobooth', 'serve', '--env-file', "`"$envFile`"", '--expect-root', "`"$($script:InstanceRoot)`"", '--expect-profile', 'dev')) `
        $script:AppRoot (Join-Path $logsDir 'backend-console.out.log') (Join-Path $logsDir 'backend-console.err.log')
    $script:vite = & $start 'vite' 'vite\bin\vite.js' $node `
        (@("`"$viteJs`"", '--host', '127.0.0.1', '--port', "$uiPort", '--strictPort')) `
        $frontend (Join-Path $logsDir 'vite-console.out.log') (Join-Path $logsDir 'vite-console.err.log')
    Wait-HttpOk -Url "http://127.0.0.1:$kioskPort/api/health" -TimeoutSeconds 90
    Wait-HttpOk -Url "$studioUrl/api/health" -TimeoutSeconds 90
}

Open-Pairing
Show-StudioLinks
