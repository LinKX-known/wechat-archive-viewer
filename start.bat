@echo off
chcp 65001 >nul
title WeChat Archive Viewer - 守护模式
cd /d "%~dp0"
echo.
echo ===========================================
echo   WeChat Archive Viewer
echo   自动守护启动 (进程挂掉会自动重启)
echo ===========================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1"
pause
