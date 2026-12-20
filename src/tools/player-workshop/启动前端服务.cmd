@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
if exist "%~dp0root-path.txt" set /p ROOT=<"%~dp0root-path.txt"
if defined ROOT if exist "%ROOT%\python\python.exe" set "PY=%ROOT%\python\python.exe"
if not defined PY if exist "%~dp0..\python\python.exe" set "PY=%~dp0..\python\python.exe"
if not defined PY if exist "%~dp0..\..\python\python.exe" set "PY=%~dp0..\..\python\python.exe"
if not defined PY (
  echo Set root-path.txt to the game root directory.
  pause
  exit /b 1
)
echo Starting player-workshop frontend API at http://127.0.0.1:8765/
"%PY%" -B "%~dp0app\server.py"
