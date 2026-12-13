# Workspace installer. Keeps runtimes, caches and data in this clone; no global installs.
[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$instance = Join-Path $repo '.local\Sandbox'
$tools = Join-Path $instance 'tools'
$nodeDir = Join-Path $tools 'node24'
$uvDir = Join-Path $tools 'uv'
$python = Join-Path $repo 'backend\.venv\Scripts\python.exe'
if ((Test-Path -LiteralPath (Join-Path $instance 'data\run\local-processes.json')) -or
    (Test-Path -LiteralPath (Join-Path $repo '.local\Main\data\run\main-processes.json'))) {
    throw 'Open STOP-WEB-APP.cmd before installing or repairing packages.'
}
New-Item -ItemType Directory -Force -Path $tools | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
function Run-Native {
    param([string] $File, [string[]] $Arguments)
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $File" }
}
if (-not (Test-Path -LiteralPath (Join-Path $nodeDir 'node.exe'))) {
    Write-Host '[1/4] Downloading Node.js 24 from nodejs.org...'
    $manifest = (Invoke-WebRequest 'https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt' -UseBasicParsing).Content
    $match = [regex]::Match($manifest, '(?m)^([a-f0-9]{64})\s+(node-v24\.[0-9.]+-win-x64\.zip)\r?$')
    if (-not $match.Success) { throw 'Could not find the official Windows Node 24 checksum.' }
    $name = $match.Groups[2].Value
    $archive = Join-Path $tools $name
    Invoke-WebRequest "https://nodejs.org/dist/latest-v24.x/$name" -OutFile $archive -UseBasicParsing
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $match.Groups[1].Value) { throw 'Node archive checksum did not match.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $tools -Force
    $extracted = Join-Path $tools $name.Substring(0, $name.Length - 4)
    # Both move targets must remain under this clone's tools directory.
    foreach ($candidate in @($extracted, $nodeDir)) {
        if (-not [IO.Path]::GetFullPath($candidate).StartsWith([IO.Path]::GetFullPath($tools) + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid tools path.' }
    }
    Move-Item -LiteralPath $extracted -Destination $nodeDir
}
$node = Join-Path $nodeDir 'node.exe'
if (-not ((& $node --version).StartsWith('v24.'))) { throw 'This workspace requires Node.js 24.' }
if (-not (Test-Path -LiteralPath (Join-Path $uvDir 'uv.exe'))) {
    Write-Host '[2/4] Downloading portable uv from the official Astral release...'
    $release = Invoke-RestMethod 'https://api.github.com/repos/astral-sh/uv/releases/latest' -Headers @{ 'User-Agent' = 'APOE-Photobooth-Setup' }
    $asset = @($release.assets | Where-Object name -EQ 'uv-x86_64-pc-windows-msvc.zip')
    if ($asset.Count -ne 1 -or $asset[0].browser_download_url -notmatch '^https://github\.com/astral-sh/uv/releases/download/') { throw 'Official uv Windows release was not found.' }
    $archive = Join-Path $tools 'uv-windows.zip'
    Invoke-WebRequest $asset[0].browser_download_url -OutFile $archive -UseBasicParsing
    if ($asset[0].PSObject.Properties['digest'] -and $asset[0].digest -match '^sha256:([a-f0-9]{64})$') {
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Matches[1]) { throw 'uv archive checksum did not match.' }
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $uvDir -Force
}
$uv = Join-Path $uvDir 'uv.exe'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $tools 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $tools 'bin'
$env:UV_PYTHON_INSTALL_BIN = 'false'
$env:UV_CACHE_DIR = Join-Path $tools 'cache\uv'
Write-Host '[3/4] Preparing Python 3.13 and locked backend dependencies...'
Run-Native $uv @('python', 'install', '3.13')
if (-not (Test-Path -LiteralPath $python)) { Run-Native $uv @('venv', '--python', '3.13', (Join-Path $repo 'backend\.venv')) }
Run-Native $uv @('pip', 'sync', '--python', $python, (Join-Path $repo 'backend\requirements-dev.lock'))
Run-Native $uv @('pip', 'install', '--python', $python, '--no-deps', '--no-build-isolation', '-e', (Join-Path $repo 'backend'))
Write-Host '[4/4] Installing locked frontend dependencies...'
$env:Path = "$nodeDir;" + $env:Path
Push-Location (Join-Path $repo 'frontend')
try { Run-Native $node @((Join-Path $nodeDir 'node_modules\npm\bin\npm-cli.js'), 'ci', '--cache', (Join-Path $tools 'cache\npm'), '--no-audit', '--no-fund') }
finally { Pop-Location }
Write-Host ''
Write-Host 'Setup complete. Open START-WEB-APP.cmd to start your studio.' -ForegroundColor Green
