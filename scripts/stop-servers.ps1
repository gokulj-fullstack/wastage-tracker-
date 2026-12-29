$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$project = Join-Path $root 'WastageTracker'
$stateFile = Join-Path $root '.runtime\servers.json'
$failed = $false

function Stop-Tree([int]$processId, [datetime]$startedUtc, [string]$name) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
    if (-not $process) {
        Write-Host "[INFO] $name is already stopped."
        return
    }
    $actualStart = [datetime]$process.CreationDate
    if ([math]::Abs(($actualStart.ToUniversalTime() - $startedUtc.ToUniversalTime()).TotalSeconds) -gt 3 -or
        $process.Name -notin @('cmd.exe', 'powershell.exe')) {
        Write-Warning "PID $processId no longer matches the recorded $name process; leaving it running."
        $script:failed = $true
        return
    }
    taskkill.exe /PID $processId /T /F | Out-Null
    if ($LASTEXITCODE -eq 0) { Write-Host "[INFO] Stopped $name process tree ($processId)." }
    else { Write-Warning "Could not stop $name process tree ($processId)."; $script:failed = $true }
}

if (Test-Path -LiteralPath $stateFile) {
    $state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    if ($state.projectRoot -ne $project) { throw 'Runtime state points to another project; refusing to stop it.' }
    foreach ($server in $state.servers) {
        Stop-Tree ([int]$server.pid) ([datetime]$server.startedUtc) ([string]$server.name)
    }
    if ($state.dockerStarted) {
        Push-Location $project
        try {
            docker compose down
            if ($LASTEXITCODE -ne 0) { Write-Warning 'Docker Compose did not stop cleanly.'; $failed = $true }
            else { Write-Host '[INFO] Stopped project Docker services.' }
        } finally { Pop-Location }
    } else {
        Write-Host '[INFO] Local DB mode: no Docker services to stop.'
    }
    if (-not $failed) { Remove-Item -LiteralPath $stateFile }
} else {
    Write-Host '[INFO] No runtime state found. Checking windows from older start.bat versions.'
    foreach ($title in @('WastageTracker-Backend', 'WastageTracker-Mobile')) {
        Get-Process cmd -ErrorAction SilentlyContinue |
            Where-Object { $_.MainWindowTitle -like "$title*" } |
            ForEach-Object {
                taskkill.exe /PID $_.Id /T /F | Out-Null
                if ($LASTEXITCODE -eq 0) { Write-Host "[INFO] Stopped legacy $title window." }
                else { $failed = $true }
            }
    }
}
if ($failed) { exit 1 }
Write-Host '[INFO] Wastage Tracker services stopped.'
