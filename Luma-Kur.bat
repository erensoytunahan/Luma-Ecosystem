@echo off
cd /d "%~dp0"
echo Close Luma before setup.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
set "result=%errorlevel%"
pause
exit /b %result%
