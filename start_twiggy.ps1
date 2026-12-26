# Twiggy Genie — Local Startup Script (Windows PowerShell)
# Starts FastAPI backend (mock LLM mode by default — zero Gemini quota)
# and React Vite frontend in separate PowerShell windows.

$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$NodeModules = Join-Path $FrontendDir "node_modules"
$PidFile = Join-Path $Root ".twiggy_pids.json"
$TempDir = "C:\Users\DELL\AppData\Local\Temp"

function Test-PortInUse([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return [bool]($conn)
}

function Get-ListeningPid([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) { return [int]$conn.OwningProcess }
    return $null
}

Write-Host ""
Write-Host "=== Twiggy Genie Local Launcher ===" -ForegroundColor Cyan

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtual environment not found at: $VenvPython"
    exit 1
}
if (-not (Test-Path $NodeModules)) {
    Write-Error "Frontend node_modules not found at: $NodeModules. Run 'npm install' in frontend/ first."
    exit 1
}

$State = @{
    started_at          = (Get-Date).ToString("o")
    backend_window_pid  = $null
    frontend_window_pid = $null
    backend_port_pid    = $null
    frontend_port_pid   = $null
}

if (Test-Path $PidFile) {
    try {
        $Existing = Get-Content $PidFile -Raw | ConvertFrom-Json
        if ($Existing.backend_window_pid) { $State.backend_window_pid = [int]$Existing.backend_window_pid }
        if ($Existing.frontend_window_pid) { $State.frontend_window_pid = [int]$Existing.frontend_window_pid }
    } catch { }
}

# ---- Backend (port 8000) ----
if (Test-PortInUse 8000) {
    $ExistingBePid = Get-ListeningPid 8000
    Write-Host "[SKIP] Port 8000 is already in use (PID: $ExistingBePid). Avoiding duplicate backend." -ForegroundColor Yellow
    $State.backend_port_pid = $ExistingBePid
} else {
    Write-Host "[START] Launching FastAPI backend on http://127.0.0.1:8000 (LLM_PROVIDER=mock)..." -ForegroundColor Green
    $BackendCmd = @"
`$Host.UI.RawUI.WindowTitle = 'Twiggy Genie - Backend (8000)'
`$env:TEMP = '$TempDir'
`$env:TMP = '$TempDir'
`$env:LLM_PROVIDER = 'mock'
`$env:MCP_SERVER_URL = 'http://127.0.0.1:8000/mcp'
Set-Location '$BackendDir'
Write-Host 'Starting Twiggy Genie Backend (LLM_PROVIDER=mock, zero Gemini quota)...' -ForegroundColor Cyan
& '$VenvPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
"@
    $BeProc = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $BackendCmd) -PassThru
    $State.backend_window_pid = [int]$BeProc.Id
}

# ---- Frontend (port 5173) ----
if (Test-PortInUse 5173) {
    $ExistingFePid = Get-ListeningPid 5173
    Write-Host "[SKIP] Port 5173 is already in use (PID: $ExistingFePid). Avoiding duplicate frontend." -ForegroundColor Yellow
    $State.frontend_port_pid = $ExistingFePid
} else {
    Write-Host "[START] Launching Vite frontend on http://127.0.0.1:5173..." -ForegroundColor Green
    $ViteBin = Join-Path $FrontendDir "node_modules\vite\bin\vite.js"
    $FrontendCmd = @"
`$Host.UI.RawUI.WindowTitle = 'Twiggy Genie - Frontend (5173)'
`$env:TEMP = '$TempDir'
`$env:TMP = '$TempDir'
Set-Location '$FrontendDir'
Write-Host 'Starting Twiggy Genie Frontend (Vite on 5173)...' -ForegroundColor Cyan
node '$ViteBin' --host 127.0.0.1 --port 5173
"@
    $FeProc = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $FrontendCmd) -PassThru
    $State.frontend_window_pid = [int]$FeProc.Id
}

# Wait briefly for both ports so we can record exact listening PIDs for stop_twiggy.ps1
$Deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $Deadline) {
    if (-not $State.backend_port_pid -and (Test-PortInUse 8000)) {
        $State.backend_port_pid = Get-ListeningPid 8000
    }
    if (-not $State.frontend_port_pid -and (Test-PortInUse 5173)) {
        $State.frontend_port_pid = Get-ListeningPid 5173
    }
    if ($State.backend_port_pid -and $State.frontend_port_pid) { break }
    Start-Sleep -Milliseconds 400
}

$State | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "=== Twiggy Genie Services ===" -ForegroundColor Cyan
Write-Host "  Frontend UI : http://127.0.0.1:5173"
Write-Host "  Backend Root: http://127.0.0.1:8000/"
Write-Host "  Health Check: http://127.0.0.1:8000/health"
Write-Host "  API Docs    : http://127.0.0.1:8000/docs"
Write-Host "  OpenAPI JSON: http://127.0.0.1:8000/openapi.json"
Write-Host "  MCP Server  : http://127.0.0.1:8000/mcp"
Write-Host ""
Write-Host "Mode: LLM_PROVIDER=mock (Gemini disabled by default — zero API quota used)." -ForegroundColor Gray
Write-Host "Stop both services cleanly with: .\stop_twiggy.ps1" -ForegroundColor Gray
Write-Host ""
