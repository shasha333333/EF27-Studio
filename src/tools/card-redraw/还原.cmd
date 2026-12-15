@echo off
chcp 65001 >nul
set PYTHONDONTWRITEBYTECODE=1
cd /d "%~dp0"
set "HINT=%~dp0root-path.txt"
set "PY="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "%ROOT%\python\python.exe" set "PY=%ROOT%\python\python.exe"
if not defined PY if exist "%~dp0..\..\python\python.exe" set "PY=%~dp0..\..\python\python.exe"
if not defined PY (
  echo 找不到 python.exe。请在 root-path.txt 写游戏根目录。
  pause
  exit /b 1
)
"%PY%" -B "%~dp0tools\还原.py"
pause
