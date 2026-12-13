[CmdletBinding()]
param()

. (Join-Path $PSScriptRoot 'lib\common.ps1')
$script:InstanceRoot = Join-Path $script:AppRoot '.local\Main'
$config = Join-Path $script:InstanceRoot 'config'
$envFile = Join-Path $config 'photobooth.env'
$clientFile = Join-Path $config 'google-drive-client.json'
if (-not (Test-Path -LiteralPath $clientFile -PathType Leaf)) {
    $clientFile = Join-Path $script:AppRoot '.local\Sandbox\config\google-drive-client.json'
}
if (-not (Test-Path -LiteralPath $clientFile -PathType Leaf)) {
    throw "Put the Desktop app OAuth JSON at $config\google-drive-client.json first."
}
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) {
    throw 'Open START-WEB-APP.cmd once to prepare Main, then stop it with STOP-WEB-APP.cmd.'
}
Write-Host 'This connects your Google account for finished guest photo exports.'
Write-Host 'Only each visit folder is shared as read-only with people who have its QR link.'
$python = Get-VenvPython
$arguments = @('-m', 'photobooth', 'connect-drive', '--client', $clientFile,
    '--env-file', $envFile, '--expect-root', $script:InstanceRoot, '--expect-profile', 'prod')
$folderFile = Join-Path $config 'google-drive-folder.txt'
if (Test-Path -LiteralPath $folderFile) {
    $arguments += @('--folder', [IO.File]::ReadAllText($folderFile).Trim())
    Write-Host 'Select the configured destination folder when Google asks.'
}
Invoke-Native $python $arguments
Write-Host 'Open START-WEB-APP.cmd to use Google Drive delivery.'
