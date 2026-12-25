@echo off
chcp 65001 >nul
title TOHA OS watchdog
REM Restart TOHA when /health stops answering. Use: toha-watchdog.bat install | uninstall | check | status
REM Logic lives in toha-watchdog.ps1 (per-user Task Scheduler task, no admin needed).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0toha-watchdog.ps1" %1
