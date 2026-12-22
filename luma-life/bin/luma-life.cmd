@echo off
setlocal
set SCRIPT_DIR=%~dp0
python "%SCRIPT_DIR%..\scripts\luma_life.py" %*
