# Stop only the processes started by run-sandbox.ps1.
# Each recorded process must match PID + creation time + exact executable + role marker in its
# command line; mismatches are refused and kept in the record. -PidFile exists for tests.
[CmdletBinding()]
param([string] $PidFile, [switch] $Studio)

. (Join-Path $PSScriptRoot 'lib\common.ps1')
$script:InstanceRoot = Join-Path $script:AppRoot '.local\Sandbox'

if (-not $PidFile) { $PidFile = Join-Path $script:InstanceRoot 'data\run\local-processes.json' }
if ($Studio) {
    if ($PSBoundParameters.ContainsKey('PidFile')) { throw '-Studio does not accept a custom record.' }
    $PidFile = Join-Path $script:AppRoot '.local\Main\data\run\main-processes.json'
}
if (-not (Test-Path -LiteralPath $PidFile)) {
    Write-Host 'APOE Photobooth is not running.'
    return
}
$record = [System.IO.File]::ReadAllText($PidFile) | ConvertFrom-Json
if ($Studio -and $record.instance -ne 'main') { throw 'Unexpected studio process record.' }
$remaining = Stop-RecordedProcesses -Entries @($record.processes)
$commit = if ($record.PSObject.Properties['commit']) { "$($record.commit)" } else { '' }
$instance = if ($Studio) { 'main' } else { 'sandbox' }
Save-ProcessRecord -Path $PidFile -Entries $remaining.ToArray() -Commit $commit -Instance $instance

if ($remaining.Count -eq 0) {
    Write-Host 'APOE Photobooth stopped.'
}
else {
    Write-Warning "$($remaining.Count) process(es) not stopped; record kept at $PidFile"
    exit 1
}
