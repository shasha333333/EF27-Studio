@echo off
rem 加卡器启动器：单行写法（不用 if 块 / for 块 / goto），这样 LF 换行也不会被 cmd 解析坏
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "APP=%~dp0addcard.py"
set "HINT=%~dp0root-path.txt"
if exist "%~dp0app\addcard.py" set "APP=%~dp0app\addcard.py"
if exist "%~dp0app\addcard.py" set "HINT=%~dp0app\root-path.txt"
set "PYW="

rem 1) 上次记住的游戏根目录（启动器或加卡器弹窗选过）
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\pythonw.exe" set "PYW=!ROOT!\python\pythonw.exe"

rem 2) 从本目录开始往上 6 层找 python\pythonw.exe
if not defined PYW if exist "%~dp0python\pythonw.exe" set "PYW=%~dp0python\pythonw.exe"
if not defined PYW if exist "%~dp0..\python\pythonw.exe" set "PYW=%~dp0..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\python\pythonw.exe" set "PYW=%~dp0..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\..\..\python\pythonw.exe"

rem 3) 找到了就启动
if defined PYW start "" "!PYW!" -B "%APP%"
if defined PYW exit /b 0

rem 4) 还找不到就弹窗让用户选游戏根目录，并记住（下次自动用）
echo 6 层内没找到养成版自带的 Python，请选择游戏根目录...
for /f "usebackq delims=" %%R in (`powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description='选择养成版根目录（含 python 与 data\gateway）'; if($d.ShowDialog() -eq 'OK'){ $d.SelectedPath }"`) do set "PICKED=%%R"
if defined PICKED if exist "!PICKED!\python\pythonw.exe" echo !PICKED!>"%HINT%"
if defined PICKED if exist "!PICKED!\python\pythonw.exe" set "PYW=!PICKED!\python\pythonw.exe"
if defined PYW start "" "!PYW!" -B "%APP%"
if defined PYW exit /b 0

echo.
echo 找不到 pythonw.exe，也没选到养成版根目录。
echo 请把本工具解压到游戏目录的 work 下再启动，或安装 Python 3。
pause
exit /b 1
