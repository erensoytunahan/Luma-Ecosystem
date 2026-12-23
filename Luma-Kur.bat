@echo off
cd /d "%~dp0"

echo Luma global kurulumu baslatiliyor (Antigravity / Codex / Claude / Cursor / Windsurf)...
powershell -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
if %errorlevel%==0 (
  echo [OK] Kurulum tamamlandi. Yeni bir sohbet acarak Luma'yi tum projelerde kullanabilirsiniz.
) else (
  echo [ERR] Kurulum sirasinda bir sorun olustu. Yukaridaki mesajlari kontrol edin.
)
pause
