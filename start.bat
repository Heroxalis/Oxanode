@echo off
setlocal

set "ROOT_DIR=%~dp0"
set "CONFIG_FILE=%ROOT_DIR%oxanode.conf"

set "API_DIR=%ROOT_DIR%services\management-api"
set "DASHBOARD_DIR=%ROOT_DIR%dashboard"

set "VENV_PYTHON=%API_DIR%\.venv\Scripts\python.exe"

echo ================================
echo       OXANODE DEVELOPMENT
echo ================================

if not exist "%CONFIG_FILE%" (
    echo [Error] oxanode.conf not found.
    exit /b 1
)

if not exist "%VENV_PYTHON%" (
    echo [Error] Management API virtual environment not found.
    exit /b 1
)

if not exist "%DASHBOARD_DIR%\node_modules" (
    echo [Error] Dashboard dependencies are missing.
    echo Run: cd dashboard ^&^& npm install
    exit /b 1
)

where python >nul 2>&1 || (
    echo [Error] Python is not installed.
    exit /b 1
)

where node >nul 2>&1 || (
    echo [Error] Node.js is not installed.
    exit /b 1
)

where npm >nul 2>&1 || (
    echo [Error] npm is not installed.
    exit /b 1
)

"%VENV_PYTHON%" -c "import uvicorn, oxanode_runner" >nul 2>&1

if errorlevel 1 (
    echo [Error] Management API dependencies are incomplete.
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
"$ErrorActionPreference = 'Stop'; ^
$config = @{}; ^
Get-Content -LiteralPath '%CONFIG_FILE%' | ForEach-Object { ^
    $line = $_.Trim(); ^
    if ($line -and -not $line.StartsWith('#')) { ^
        $parts = $line -split '=', 2; ^
        if ($parts.Count -eq 2) { $config[$parts[0].Trim()] = $parts[1].Trim() } ^
    } ^
}; ^
foreach ($key in @('OXANODE_HOST','OXANODE_API_PORT','OXANODE_DASHBOARD_PORT','OXANODE_API_URL')) { ^
    if (-not $config.ContainsKey($key) -or [string]::IsNullOrWhiteSpace($config[$key])) { ^
        throw ('Missing configuration: ' + $key) ^
    } ^
}; ^
$hostAddress = $config['OXANODE_HOST']; ^
$apiPort = $config['OXANODE_API_PORT']; ^
$dashboardPort = $config['OXANODE_DASHBOARD_PORT']; ^
$apiUrl = $config['OXANODE_API_URL']; ^
if ($apiPort -notmatch '^\d{1,5}$' -or [int]$apiPort -lt 1 -or [int]$apiPort -gt 65535) { throw 'Invalid API port.' }; ^
if ($dashboardPort -notmatch '^\d{1,5}$' -or [int]$dashboardPort -lt 1 -or [int]$dashboardPort -gt 65535) { throw 'Invalid Dashboard port.' }; ^
if ($apiPort -eq $dashboardPort) { throw 'API and Dashboard ports must be different.' }; ^
$api = $null; ^
$dashboard = $null; ^
try { ^
    Write-Host '[Oxanode] Starting Management API...'; ^
    $api = Start-Process -FilePath '%VENV_PYTHON%' -ArgumentList @('-m','uvicorn','app.main:app','--host',$hostAddress,'--port',$apiPort,'--reload') -WorkingDirectory '%API_DIR%' -PassThru -NoNewWindow; ^
    Start-Sleep -Seconds 2; ^
    if ($api.HasExited) { throw 'Management API failed to start.' }; ^
    Write-Host '[Oxanode] Starting Dashboard...'; ^
    $env:OXANODE_API_URL = $apiUrl; ^
    $dashboard = Start-Process -FilePath 'npm.cmd' -ArgumentList @('run','dev','--','--hostname',$hostAddress,'--port',$dashboardPort) -WorkingDirectory '%DASHBOARD_DIR%' -PassThru -NoNewWindow; ^
    Start-Sleep -Seconds 2; ^
    if ($dashboard.HasExited) { throw 'Dashboard failed to start.' }; ^
    Write-Host ''; ^
    Write-Host '================================'; ^
    Write-Host '       OXANODE IS STARTING'; ^
    Write-Host '================================'; ^
    Write-Host ('Management API: http://' + $hostAddress + ':' + $apiPort); ^
    Write-Host ('API Health:     http://' + $hostAddress + ':' + $apiPort + '/api/health'); ^
    Write-Host ('Dashboard:      http://' + $hostAddress + ':' + $dashboardPort); ^
    Write-Host ''; ^
    Write-Host 'Press Ctrl+C to stop Oxanode.'; ^
    while (-not $api.HasExited -and -not $dashboard.HasExited) { Start-Sleep -Milliseconds 500 }; ^
    if ($api.HasExited) { throw 'Management API exited unexpectedly.' }; ^
    if ($dashboard.HasExited) { throw 'Dashboard exited unexpectedly.' }; ^
} catch { ^
    Write-Host ('[Oxanode] ' + $_.Exception.Message); ^
} finally { ^
    if ($dashboard -and -not $dashboard.HasExited) { taskkill /PID $dashboard.Id /T /F | Out-Null }; ^
    if ($api -and -not $api.HasExited) { taskkill /PID $api.Id /T /F | Out-Null }; ^
    Write-Host '[Oxanode] Services stopped.' ^
}"

endlocal