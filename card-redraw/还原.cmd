@echo off
chcp 65001 >nul
set PYTHONDONTWRITEBYTECODE=1
"%~dp0..\..\python\python.exe" -B "%~dp0tools\还原.py"
pause
