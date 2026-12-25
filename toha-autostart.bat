@echo off
chcp 65001 >nul
title Tu khoi dong TOHA OS
REM Tu khoi dong TOHA cung Windows. Dung: toha-autostart.bat install | uninstall | status
REM Logic nam trong toha-autostart.ps1 (ghi/xoa muc TohaOS trong HKCU Run, khong can quyen
REM admin). Bat roi thi dang nhap may la server tu chay nen va tu mo dashboard (0.306.0).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0toha-autostart.ps1" %1
