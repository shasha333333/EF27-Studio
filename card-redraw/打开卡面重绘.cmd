@echo off
setlocal
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "PYW=%~dp0..\..\python\pythonw.exe"
if exist "%PYW%" (
  start "" "%PYW%" -B "%~dp0redraw_ui.py"
  exit /b 0
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw -B "%~dp0redraw_ui.py"
  exit /b 0
)
echo 找不到 pythonw.exe。
echo 请把本工具放回游戏目录的 work\ef27-card-redraw 下，或安装 Python 3。
pause
exit /b 1
