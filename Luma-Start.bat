@echo off
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
  echo Opening Luma in your browser...
  py -3 luma-life\scripts\luma_life.py app
  goto :end
)

where python >nul 2>&1
if %errorlevel%==0 (
  echo Opening Luma in your browser...
  python luma-life\scripts\luma_life.py app
  goto :end
)

echo Python 3 not found.
echo Install Python 3.10+ from python.org and try again.
pause
exit /b 1

:end
if %errorlevel% neq 0 pause
