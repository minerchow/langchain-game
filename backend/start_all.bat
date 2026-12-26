@echo off
REM Start all AI assistant services: main(8000) + MCP(8003) + Chroma(8002)
cd /d %~dp0

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found. Run "uv sync" in backend dir first.
    pause
    exit /b 1
)

echo [1/3] Starting Chroma :8002 ...
REM Chroma writes temp files while compacting its metadata segment. When the system TEMP folder is
REM not writable for this process, writes start failing with "Error in compaction" after a while.
REM Give Chroma its own writable TEMP (data\ is git-ignored). Remove these two lines if not wanted.
if not exist "data\tmp" mkdir "data\tmp"
start "chroma-8002" cmd /k "set TEMP=%~dp0data\tmp&& set TMP=%~dp0data\tmp&& .venv\Scripts\chroma.exe run --path ./chroma_data --port 8002"

REM let chroma be ready first, so RAG search won't fail at startup
ping -n 4 127.0.0.1 >nul

echo [2/3] Starting MCP server :8003 ...
start "mcp-8003" cmd /k ".venv\Scripts\python.exe -m mcp_server"

ping -n 3 127.0.0.1 >nul

echo [3/3] Starting main backend :8000 ...
start "backend-8000" cmd /k ".venv\Scripts\python.exe -m uvicorn main:app --reload"

ping -n 4 127.0.0.1 >nul
echo.
echo All services started:
echo   main    http://127.0.0.1:8000/docs
echo   MCP     http://127.0.0.1:8003/mcp
echo   Chroma  http://localhost:8002
echo To stop all, run stop_all.bat
