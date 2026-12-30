@echo off
REM Stop all AI assistant services (kill PIDs listening on ports)
REM and close the console windows opened by start_all.bat
echo Stopping services...

REM 1) Close the cmd /k windows by title first (/T kills the process tree)
taskkill /FI "WINDOWTITLE eq chroma-8002*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq mcp-8003*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq backend-8000*" /T /F >nul 2>&1

REM 2) Titles can be empty (start under Windows Terminal); match the launch
REM    command line of those cmd /k windows and close their whole process tree
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'cmd.exe' -and $_.CommandLine -match 'chroma\.exe run|-m mcp_server|-m uvicorn main:app' } | ForEach-Object { Write-Host ('  closing console PID ' + $_.ProcessId); & taskkill /PID $_.ProcessId /T /F 2>$null | Out-Null }"

REM 3) Stop anything still listening on the ports (started outside start_all.bat)
REM    /T also kills the child spawned by uvicorn --reload
powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 8000,8003,8002 } | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Write-Host ('  stopping listener PID ' + $_); & taskkill /PID $_ /T /F 2>$null | Out-Null }"

REM fallback: kill leftover chroma processes (data dir is on disk, safe to kill)
taskkill /IM chroma.exe /F >nul 2>&1

echo All services stopped. This window will close.
ping -n 2 127.0.0.1 >nul
exit
