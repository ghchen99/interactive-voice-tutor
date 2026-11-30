<#
.SYNOPSIS
  Runs the whole voice tutor locally: Agent Server, voice gateway and frontend.

.DESCRIPTION
  Starts all three services in this terminal, waits until they respond, then keeps
  running until you press Ctrl+C or one service exits. All services are stopped together.

.PARAMETER Open
  Open the app in the default browser once everything is ready.

.EXAMPLE
  .\dev.ps1 -Open
#>
param([switch]$Open)

$ErrorActionPreference = 'Stop'
$backend = Join-Path $PSScriptRoot 'backend'
$frontend = Join-Path $PSScriptRoot 'frontend'

$services = @(
    @{ Name = 'Agent Server'; Port = 2024; Url = 'http://127.0.0.1:2024/ok'; Dir = $backend
       File = "$backend\.venv\Scripts\langgraph.exe"; Args = @('dev', '--no-browser', '--port', '2024') }
    @{ Name = 'Voice gateway'; Port = 8000; Url = 'http://127.0.0.1:8000/healthz'; Dir = $backend
       File = "$backend\.venv\Scripts\uvicorn.exe"; Args = @('voice.app:app', '--port', '8000') }
    @{ Name = 'Frontend'; Port = 5173; Url = 'http://localhost:5173/'; Dir = $frontend
       File = 'npm.cmd'; Args = @('run', 'dev', '--', '--port', '5173', '--strictPort') }
)

if (-not (Test-Path "$backend\.env")) {
    throw 'Missing backend\.env. Copy backend\.env.example to backend\.env and fill in the Azure values.'
}
foreach ($service in $services) {
    if (Get-NetTCPConnection -LocalPort $service.Port -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $($service.Port) for $($service.Name) is already in use. Stop whatever is using it and try again."
    }
}
if (-not (Test-Path "$backend\.venv")) {
    Write-Host 'Installing backend dependencies...' -ForegroundColor Cyan
    uv sync --directory $backend
}
if (-not (Test-Path "$frontend\node_modules")) {
    Write-Host 'Installing frontend dependencies...' -ForegroundColor Cyan
    npm install --prefix $frontend
}

# The LangGraph CLI prints emoji, which fails on the default Windows console encoding.
$env:PYTHONIOENCODING = 'utf-8'
$processes = @()
try {
    foreach ($service in $services) {
        Write-Host "Starting $($service.Name) on port $($service.Port)..." -ForegroundColor Cyan
        $processes += Start-Process -FilePath $service.File -ArgumentList $service.Args `
            -WorkingDirectory $service.Dir -NoNewWindow -PassThru
    }

    foreach ($service in $services) {
        $deadline = (Get-Date).AddSeconds(90)
        while ($true) {
            if ($processes | Where-Object HasExited) { throw "$($service.Name) stopped while starting. See the output above." }
            try {
                Invoke-WebRequest $service.Url -UseBasicParsing -TimeoutSec 2 | Out-Null
                break
            } catch {
                if ((Get-Date) -gt $deadline) { throw "$($service.Name) did not respond at $($service.Url)." }
                Start-Sleep -Milliseconds 500
            }
        }
    }

    Write-Host ''
    Write-Host 'Voice tutor is ready: http://localhost:5173  (Ctrl+C to stop)' -ForegroundColor Green
    Write-Host ''
    if ($Open) { Start-Process 'http://localhost:5173' }

    while (-not ($processes | Where-Object HasExited)) { Start-Sleep -Seconds 1 }
    Write-Warning 'A service exited, so stopping the others.'
} finally {
    foreach ($process in $processes) {
        if (-not $process.HasExited) {
            # /T also stops child processes such as reloaders and the node process behind npm.
            taskkill /PID $process.Id /T /F *> $null
        }
    }
    Write-Host 'All services stopped.' -ForegroundColor Cyan
}
