@echo off
REM Stop all AI assistant services (kill PIDs listening on ports)
REM and close the console windows opened by start_all.bat
echo Stopping services...

REM close console windows by their window titles first (/T kills the process tree)
taskkill /FI "WINDOWTITLE eq chroma-8002*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq mcp-8003*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq backend-8000*" /T /F >nul 2>&1

REM kill anything still listening on the ports (e.g. started outside start_all.bat)
call :kill_port 8000 "main"
call :kill_port 8003 "mcp"
call :kill_port 8002 "chroma"

REM fallback: kill leftover chroma processes (data dir is on disk, safe to kill)
taskkill /IM chroma.exe /F >nul 2>&1

echo All services stopped. This window will close.
ping -n 2 127.0.0.1 >nul
exit

:kill_port
REM %1=port %2=name
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%1 " ^| findstr "LISTENING"') do (
    echo   stopping %2 (PID %%a)
    taskkill /PID %%a /F >nul 2>&1
)
exit /b 0
