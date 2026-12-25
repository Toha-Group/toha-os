@echo off
chcp 65001 >nul
title Khoi dong TOHA OS
cd /d "%~dp0"

echo Bat TOHA OS chay NEN - khong con cua so den (port 7777)...
REM Viec tat instance cu + chay server AN giao het cho start-toha.vbs (cua so an hoan toan).
REM Log ghi vao server\toha.log (mo file do neu can xem loi). Tat server: stop-toha.bat.
wscript //nologo start-toha.vbs

echo.
echo Da bat. Cho ~10 giay roi mo http://localhost:7777 va bam Ctrl+Shift+R.
echo (Tat server: chay stop-toha.bat. Xem loi: mo file server\toha.log)
timeout /t 4 >nul
