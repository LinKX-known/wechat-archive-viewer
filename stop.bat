@echo off
chcp 65001 >nul
title 停止 WeChat Archive Viewer
echo 正在停止前后端服务...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000,3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction Stop; Write-Host ('已停止 PID ' + $_.OwningProcess) } catch {} }"
echo 完成。
timeout /t 2 >nul
