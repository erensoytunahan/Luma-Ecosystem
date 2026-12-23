@echo off
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
  echo Luma aciliyor... Tarayiciniz otomatik olarak acilacak.
  py -3 luma-life\scripts\luma_life.py app
  goto :end
)

where python >nul 2>&1
if %errorlevel%==0 (
  echo Luma aciliyor... Tarayiciniz otomatik olarak acilacak.
  python luma-life\scripts\luma_life.py app
  goto :end
)

echo Python 3 bulunamadi / Python 3 not found.
echo Lutfen python.org adresinden Python 3.9+ kurun ve tekrar deneyin.
pause
exit /b 1

:end
if %errorlevel% neq 0 pause
