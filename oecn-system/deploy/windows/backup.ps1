param(
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string]$Config,
    [string]$TaskName = 'OECN Backend',
    [string]$Destination = 'C:\ProgramData\OECN\backups'
)
$ErrorActionPreference = 'Stop'
$Project = (Resolve-Path -LiteralPath $Project).Path
$values = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
$data = [System.IO.Path]::GetFullPath($values.OECN_VAR_DIR)
$outputRoot = [System.IO.Path]::GetFullPath($Destination)
$publicRoot = Split-Path -Parent ([System.IO.Path]::GetFullPath($values.OECN_STATIC_ROOT))
foreach ($private in @($data, $outputRoot)) {
    if ($private.Equals($publicRoot, [StringComparison]::OrdinalIgnoreCase) -or
        $private.StartsWith($publicRoot.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Private data and backups must be outside the IIS public directory.'
    }
}
$task = Get-ScheduledTask -TaskName $TaskName
$wasRunning = $task.State -eq 'Running'
$wasEnabled = $task.Settings.Enabled
try {
    # Disable restart triggers for the entire maintenance window.
    if ($wasEnabled) { Disable-ScheduledTask -TaskName $TaskName | Out-Null }
    if ($wasRunning) { Stop-ScheduledTask -TaskName $TaskName }
    $deadline = (Get-Date).AddSeconds(60)
    while (Get-NetTCPConnection -LocalPort 8878 -State Listen -ErrorAction SilentlyContinue) {
        if ((Get-Date) -ge $deadline) { throw 'Backend is still listening; backup cancelled.' }
        Start-Sleep -Milliseconds 250
    }
    if (-not (Test-Path -LiteralPath $outputRoot)) {
        New-Item -ItemType Directory -Path $outputRoot | Out-Null
    }
    $archive = Join-Path $outputRoot ('oecn-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N') + '.zip')
    & (Join-Path $Project '.venv\Scripts\python.exe') (Join-Path $Project 'tools\backup.py') --data-dir $data --output $archive
    if ($LASTEXITCODE -ne 0) { throw 'Verified backup failed.' }
} finally {
    if ($wasEnabled) { Enable-ScheduledTask -TaskName $TaskName | Out-Null }
    if ($wasRunning -and $wasEnabled) { Start-ScheduledTask -TaskName $TaskName }
}
