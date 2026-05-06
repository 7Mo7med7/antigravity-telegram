param()

# ====================================================================
# Antigravity Telegram Bridge - Startup Script
# Starts both the Telegram Bot and the Auto-Trigger daemon
# ====================================================================

$ProjectDir = "C:\Users\ELMUSTAFA\antigravity-telegram"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Antigravity Telegram Bridge Launcher" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Kill any existing instances
Write-Host "[1/4] Cleaning up old processes..." -ForegroundColor Yellow
$processes = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -match 'src\.main' -and $_.Name -match 'python' }
foreach ($p in $processes) {
    Try {
        Stop-Process -Id $p.ProcessId -Force
        Write-Host "  Stopped process $($p.ProcessId)" -ForegroundColor Gray
    } Catch {
        Write-Host "  Failed to stop process $($p.ProcessId)" -ForegroundColor Red
    }
}

$triggerProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -match 'auto_trigger_win' -and $_.Name -match 'python' }
foreach ($p in $triggerProcesses) {
    Try {
        Stop-Process -Id $p.ProcessId -Force
        Write-Host "  Stopped trigger process $($p.ProcessId)" -ForegroundColor Gray
    } Catch {}
}

Start-Sleep -Seconds 2

# Check if virtual environment exists, if not use system python
Write-Host "[2/4] Detecting Python environment..." -ForegroundColor Yellow
$venvPython = Join-Path $ProjectDir "env\Scripts\python.exe"
if (Test-Path $venvPython) {
    $pythonPath = $venvPython
    Write-Host "  Using venv: $pythonPath" -ForegroundColor Green
} else {
    $pythonPath = "python"
    Write-Host "  Using system Python" -ForegroundColor Yellow
}

# Start the Telegram Bot (bot mode)
Write-Host "[3/4] Starting Telegram Bot..." -ForegroundColor Yellow
$botArgs = @("-m", "src.main", "--mode", "bot")
Start-Process -FilePath $pythonPath -ArgumentList $botArgs -WorkingDirectory $ProjectDir -WindowStyle Hidden -RedirectStandardOutput "$ProjectDir\bot_stdout.log" -RedirectStandardError "$ProjectDir\bot_stderr.log"
Write-Host "  Bot started in background" -ForegroundColor Green

Start-Sleep -Seconds 1

# Start the Auto-Trigger daemon
Write-Host "[4/4] Starting Auto-Trigger Daemon..." -ForegroundColor Yellow
$triggerArgs = @("$ProjectDir\auto_trigger_win.py")
Start-Process -FilePath $pythonPath -ArgumentList $triggerArgs -WorkingDirectory $ProjectDir -WindowStyle Hidden -RedirectStandardOutput "$ProjectDir\trigger_stdout.log" -RedirectStandardError "$ProjectDir\trigger_stderr.log"
Write-Host "  Auto-Trigger daemon started" -ForegroundColor Green

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  All services started successfully!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""
Write-Host "Services running:" -ForegroundColor Cyan
Write-Host "  - Telegram Bot (receives messages)" -ForegroundColor White
Write-Host "  - Auto-Trigger (sends to Antigravity)" -ForegroundColor White
Write-Host ""
Write-Host "Logs:" -ForegroundColor Cyan
Write-Host "  - Bot: $ProjectDir\bot_stdout.log" -ForegroundColor White
Write-Host "  - Bot errors: $ProjectDir\bot_stderr.log" -ForegroundColor White
Write-Host "  - Trigger: $ProjectDir\trigger_stdout.log" -ForegroundColor White
Write-Host "  - Trigger: $ProjectDir\auto_trigger.log" -ForegroundColor White
Write-Host ""
Write-Host "TIP: Install 'Antigravity Automation' extension" -ForegroundColor Yellow
Write-Host "     in Antigravity IDE for best results!" -ForegroundColor Yellow
