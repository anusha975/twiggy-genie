# Twiggy Genie — Safe Local Shutdown Script (Windows PowerShell)
# Stops ONLY the processes recorded by start_twiggy.ps1 (plus verified child processes
# in their process tree). Never kills unrelated Python or Node processes.

$ErrorActionPreference = "Continue"

$Root = $PSScriptRoot
$PidFile = Join-Path $Root ".twiggy_pids.json"

function Stop-ProcessTree([int]$ParentPid, [string]$Label) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $ParentPid" -ErrorAction SilentlyContinue
    if (-not $proc) { return }

    # Recursively stop child processes spawned under this specific parent
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ParentPid" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-ProcessTree -ParentPid ([int]$child.ProcessId) -Label "$Label child"
    }

    try {
        Stop-Process -Id $ParentPid -Force -ErrorAction Stop
        Write-Host "[STOPPED] $Label (PID: $ParentPid)" -ForegroundColor Green
    } catch {
        Write-Host "[WARN] Could not stop $Label (PID: $ParentPid): $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "=== Stopping Twiggy Genie ===" -ForegroundColor Cyan

if (-not (Test-Path $PidFile)) {
    Write-Host "No .twiggy_pids.json found. Nothing tracked to stop." -ForegroundColor Yellow
    Write-Host "No unrelated Python or Node processes were touched." -ForegroundColor Gray
    exit 0
}

$State = Get-Content $PidFile -Raw | ConvertFrom-Json

# Stop tracked launcher windows (and their child uvicorn/vite processes)
if ($State.backend_window_pid) {
    Stop-ProcessTree -ParentPid ([int]$State.backend_window_pid) -Label "Backend window"
}
if ($State.frontend_window_pid) {
    Stop-ProcessTree -ParentPid ([int]$State.frontend_window_pid) -Label "Frontend window"
}

# Only stop recorded listening PIDs if their command line clearly belongs to Twiggy Genie
if ($State.backend_port_pid) {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$State.backend_port_pid)" -ErrorAction SilentlyContinue
    if ($p -and $p.CommandLine -match "uvicorn" -and $p.CommandLine -match "app\.main:app") {
        Stop-ProcessTree -ParentPid ([int]$State.backend_port_pid) -Label "Backend server"
    }
}
if ($State.frontend_port_pid) {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$State.frontend_port_pid)" -ErrorAction SilentlyContinue
    if ($p -and $p.CommandLine -match "vite" -and $p.CommandLine -match "5173") {
        Stop-ProcessTree -ParentPid ([int]$State.frontend_port_pid) -Label "Frontend server"
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Done. Unrelated Python and Node processes were left untouched." -ForegroundColor Gray
Write-Host ""
