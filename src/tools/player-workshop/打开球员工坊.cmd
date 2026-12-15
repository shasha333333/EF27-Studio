@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "HINT=%~dp0root-path.txt"
set "PY="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "%ROOT%\python\pythonw.exe" set "PY=%ROOT%\python\pythonw.exe"
if not defined PY if exist "%~dp0..\python\pythonw.exe" set "PY=%~dp0..\python\pythonw.exe"
if not defined PY if exist "%~dp0..\..\python\pythonw.exe" set "PY=%~dp0..\..\python\pythonw.exe"
if not defined PY (
  echo Set root-path.txt to the game root directory.
  pause
  exit /b 1
)
start "" "%PY%" -B "%~dp0app\main.py"
