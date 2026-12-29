@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "HINT=%~dp0root-path.txt"
set "PYW="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\pythonw.exe" set "PYW=!ROOT!\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\python\pythonw.exe" set "PYW=%~dp0..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\python\pythonw.exe" set "PYW=%~dp0..\..\python\pythonw.exe"
if defined PYW (
  start "" "!PYW!" -B "%~dp0redraw_ui.py"
  exit /b 0
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw -B "%~dp0redraw_ui.py"
  exit /b 0
)
echo 找不到 pythonw.exe。请在 root-path.txt 写游戏根目录（含 python 与 data\gateway），或安装 Python 3。
pause
exit /b 1
