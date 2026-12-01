@echo off
chcp 65001 >nul
title WeChat Archive Viewer

echo ========================================
echo   WeChat Archive Viewer - Starting...
echo ========================================
echo.

:: Start backend
echo [1/2] Starting backend (port 8000)...
cd /d "%~dp0backend"
start /B python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

:: Wait for backend
timeout /t 5 /nobreak >nul

:: Start frontend
echo [2/2] Starting frontend (port 3000)...
cd /d "%~dp0frontend"
start /B node node_modules\vite\bin\vite.js --host 127.0.0.1 --port 3000

:: Wait for frontend
timeout /t 8 /nobreak >nul

echo.
echo ========================================
echo   Ready!
echo   Frontend: http://127.0.0.1:3000
echo   API Docs: http://127.0.0.1:8000/docs
echo ========================================
echo.
echo Press any key to stop all services...
pause >nul

:: Cleanup
taskkill /F /FI "WINDOWTITLE eq WeChat Archive Viewer" 2>nul
echo Stopped.
