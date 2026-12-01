# WeChat Archive Viewer - launcher with auto-restart watchdog
# Usage: double-click start.bat  (or run: powershell -ExecutionPolicy Bypass -File run.ps1)
# Keeps backend/frontend alive: if a process dies it is restarted automatically.

param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [int]$CheckIntervalSec = 15,
    [switch]$NoWatch
)

$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'
$LogDir = Join-Path $Root 'logs'
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$RunLog = Join-Path $LogDir 'run.log'

function Write-Log([string]$msg, [string]$level = 'INFO') {
    $ts = Get-Date -Format 'HH:mm:ss'
    $line = "[$ts][$level] $msg"
    Write-Host $line
    try { Add-Content -Path $RunLog -Value $line -Encoding UTF8 } catch {}
}

function Test-Endpoint([string]$url) {
    try {
        $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 6
        return ($r.StatusCode -ge 200 -and $r.StatusCode -lt 500)
    } catch {
        return $false
    }
}

function Get-PortOwner([int]$port) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conns) { return ($conns | Select-Object -First 1).OwningProcess }
    return $null
}

function Start-Backend {
    Write-Log "Starting backend on port $BackendPort ..."
    $log = Join-Path $LogDir 'backend.log'
    $err = Join-Path $LogDir 'backend.err.log'
    # Use cmd redirection (avoids Start-Process -Redirect* env quirks)
    $inner = "cd /d `"$BackendDir`" && python -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort > `"$log`" 2> `"$err`""
    $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $inner -WindowStyle Hidden -PassThru
    return $p
}

function Start-Frontend {
    Write-Log "Starting frontend on port $FrontendPort ..."
    $log = Join-Path $LogDir 'frontend.log'
    $err = Join-Path $LogDir 'frontend.err.log'
    $inner = "cd /d `"$FrontendDir`" && node node_modules\vite\bin\vite.js --host 127.0.0.1 --port $FrontendPort > `"$log`" 2> `"$err`""
    $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $inner -WindowStyle Hidden -PassThru
    return $p
}

Write-Host ''
Write-Host '==========================================='
Write-Host '  WeChat Archive Viewer - watchdog mode'
Write-Host '==========================================='
Write-Host ''

# --- free ports ---
foreach ($port in @($BackendPort, $FrontendPort)) {
    $owner = Get-PortOwner $port
    if ($owner) {
        Write-Log "Port $port held by PID $owner - stopping it" 'WARN'
        try { Stop-Process -Id $owner -Force -ErrorAction Stop } catch {}
        Start-Sleep -Seconds 2
    }
}

# --- first start ---
$backendProc = Start-Backend
Write-Log 'Waiting for backend to load moments data (up to 90s) ...'
$ok = $false
for ($i = 0; $i -lt 45; $i++) {
    Start-Sleep -Seconds 2
    if (Test-Endpoint "http://127.0.0.1:$BackendPort/api/health") { $ok = $true; break }
}
if ($ok) { Write-Log 'Backend ready OK' } else { Write-Log 'Backend startup timed out - will keep retrying' 'WARN' }

$frontendProc = Start-Frontend
Write-Log 'Waiting for frontend (up to 40s) ...'
$fok = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 2
    if (Test-Endpoint "http://127.0.0.1:$FrontendPort") { $fok = $true; break }
}
if ($fok) { Write-Log 'Frontend ready OK' } else { Write-Log 'Frontend startup timed out' 'WARN' }

Write-Host ''
Write-Host "  Open:  http://127.0.0.1:$FrontendPort"
Write-Host "  API:   http://127.0.0.1:$BackendPort/docs"
Write-Host "  Logs:  $LogDir"
Write-Host ''
Write-Host '  Watchdog active - dead processes are restarted. Press Ctrl+C to stop.'
Write-Host ''

try { Start-Process "http://127.0.0.1:$FrontendPort" } catch {}

if ($NoWatch) {
    Write-Log 'NoWatch mode: startup done, skipping watchdog loop'
    exit 0
}

# --- watchdog loop ---
$restartBackend = 0
$restartFrontend = 0
while ($true) {
    Start-Sleep -Seconds $CheckIntervalSec

    $backendAlive = ($backendProc -and -not $backendProc.HasExited)
    $backendHealthy = Test-Endpoint "http://127.0.0.1:$BackendPort/api/health"
    if (-not $backendAlive -or -not $backendHealthy) {
        $restartBackend++
        Write-Log "Backend down (alive=$backendAlive healthy=$backendHealthy) - restart #$restartBackend" 'WARN'
        if ($backendProc -and -not $backendProc.HasExited) { try { $backendProc.Kill() } catch {} }
        $owner = Get-PortOwner $BackendPort
        if ($owner) { try { Stop-Process -Id $owner -Force } catch {} }
        Start-Sleep -Seconds 2
        $backendProc = Start-Backend
        Start-Sleep -Seconds 20
    }

    $frontendAlive = ($frontendProc -and -not $frontendProc.HasExited)
    $frontendHealthy = Test-Endpoint "http://127.0.0.1:$FrontendPort"
    if (-not $frontendAlive -or -not $frontendHealthy) {
        $restartFrontend++
        Write-Log "Frontend down (alive=$frontendAlive healthy=$frontendHealthy) - restart #$restartFrontend" 'WARN'
        if ($frontendProc -and -not $frontendProc.HasExited) { try { $frontendProc.Kill() } catch {} }
        $owner = Get-PortOwner $FrontendPort
        if ($owner) { try { Stop-Process -Id $owner -Force } catch {} }
        Start-Sleep -Seconds 2
        $frontendProc = Start-Frontend
        Start-Sleep -Seconds 10
    }
}
