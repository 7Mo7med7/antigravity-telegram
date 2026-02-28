param()

# Kill any existing instances
$processes = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -match 'src\.main' -and $_.Name -match 'python' }
foreach ($p in $processes) {
    Try {
        Stop-Process -Id $p.ProcessId -Force
    } Catch {
        Write-Host "Failed to stop process $($p.ProcessId)"
    }
}

# Wait for a moment to ensure ports and handles are closed
Start-Sleep -Seconds 2

# Path to python executable inside virtual environment
$pythonPath = "C:\Users\jacks\OneDrive\IA\Antigravity\Nexus Prime Ai\nexus-prime-icu-ai\antigravity-telegram\.venv\Scripts\python.exe"
$mainScript = "-m"
$scriptModule = "src.main"
$modeArg = "--mode"
$modeVal = "bot"

$args = @($mainScript, $scriptModule, $modeArg, $modeVal)

Write-Host "Starting Telegram Bridge bot in background..."
Start-Process -FilePath $pythonPath -ArgumentList $args -WindowStyle Hidden -RedirectStandardOutput "bridge.log" -RedirectStandardError "bridge_error.log"

Write-Host "🚀 Telegram Bridge (Bot mode) started persistently in background!"
Write-Host "Logs are being written to: bridge.log and bridge_error.log"
