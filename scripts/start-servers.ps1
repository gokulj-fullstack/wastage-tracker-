param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot,
    [int]$DockerStarted = 0,
    [switch]$Hidden,
    [ValidateSet('go', 'dev-client')][string]$ExpoMode = 'go'
)

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath $ProjectRoot).Path
$backend = Join-Path $project 'backend'
$mobile = Join-Path $project 'mobile'
$stateDir = Join-Path (Split-Path -Parent $project) '.runtime'
$stateFile = Join-Path $stateDir 'servers.json'
New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
if (Test-Path -LiteralPath $stateFile) {
    $previous = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    foreach ($server in $previous.servers) {
        $running = Get-CimInstance Win32_Process -Filter "ProcessId = $($server.pid)" -ErrorAction SilentlyContinue
        if ($running -and [math]::Abs((([datetime]$running.CreationDate).ToUniversalTime() - ([datetime]$server.startedUtc).ToUniversalTime()).TotalSeconds) -le 3) {
            throw "Wastage Tracker $($server.name) is already running. Run stop.bat first."
        }
    }
    Remove-Item -LiteralPath $stateFile
}

function Start-Server([string]$name, [string]$workingDir, [string]$command) {
    $options = @{ FilePath = $env:ComSpec; ArgumentList = @('/k', $command); WorkingDirectory = $workingDir; PassThru = $true }
    if ($Hidden) { $options.WindowStyle = 'Hidden' }
    $process = Start-Process @options
    Start-Sleep -Milliseconds 200
    if ($process.HasExited) { throw "$name exited immediately with code $($process.ExitCode)." }
    return [pscustomobject]@{
        name = $name
        pid = $process.Id
        startedUtc = $process.StartTime.ToUniversalTime().ToString('o')
    }
}

$allowedHosts = $env:DJANGO_ALLOWED_HOSTS
if ([string]::IsNullOrWhiteSpace($allowedHosts)) {
    $lanIp = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceAlias -notmatch 'Loopback|vEthernet' -and $_.IPAddress -notlike '169.254.*' } |
        Select-Object -First 1 -ExpandProperty IPAddress
    $allowedHosts = if ($lanIp) { "localhost,127.0.0.1,$lanIp" } else { "localhost,127.0.0.1" }
}
$envLoader = if (Test-Path -LiteralPath (Join-Path $backend '.local_env.bat')) { '.local_env.bat' } else { 'local.env.bat' }
$backendCommand = 'title WastageTracker-Backend && cd /d "' + $backend + '" && call "' + $envLoader + '" && set "DJANGO_ALLOWED_HOSTS=' + $allowedHosts + '" && .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000'
$mobileCommand = 'title WastageTracker-Mobile && cd /d "' + $mobile + '" && npx expo start --' + $ExpoMode
$servers = @()
try {
    $servers += Start-Server 'backend' $backend $backendCommand
    $servers += Start-Server 'mobile' $mobile $mobileCommand
    [pscustomobject]@{ projectRoot = $project; dockerStarted = [bool]$DockerStarted; servers = $servers } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $stateFile -Encoding UTF8
    Write-Host "[INFO] Started backend PID $($servers[0].pid) and mobile PID $($servers[1].pid)."
} catch {
    foreach ($server in $servers) { taskkill.exe /PID $server.pid /T /F 2>$null | Out-Null }
    throw
}
