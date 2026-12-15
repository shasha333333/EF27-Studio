@echo off
rem 启动前把本地 cpk 改动组件重放到当前 live 包，然后拉起官方启动器。
rem 目录解析与加卡器一致：root-path.txt → 往上 6 层找 python → 弹窗选游戏根目录并记住。
rem 诊断：set NO_LAUNCH=1 再运行，只修复不启动游戏。
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "HINT=%~dp0root-path.txt"
set "PY="

rem 1) 上次记住的游戏根
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\python.exe" set "PY=!ROOT!\python\python.exe"

rem 2) 从本目录往上最多 6 层找 python\python.exe
if not defined PY if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
if not defined PY if exist "%~dp0..\python\python.exe" set "PY=%~dp0..\python\python.exe"
if not defined PY if exist "%~dp0..\..\python\python.exe" set "PY=%~dp0..\..\python\python.exe"
if not defined PY if exist "%~dp0..\..\..\python\python.exe" set "PY=%~dp0..\..\..\python\python.exe"
if not defined PY if exist "%~dp0..\..\..\..\python\python.exe" set "PY=%~dp0..\..\..\..\python\python.exe"
if not defined PY if exist "%~dp0..\..\..\..\..\python\python.exe" set "PY=%~dp0..\..\..\..\..\python\python.exe"

if not defined PY goto :pick
goto :run

:run
for %%D in ("!PY!\..\..") do set "GAME=%%~fD"
"!PY!" -B "%~dp0reapply.py" %*
if errorlevel 1 goto :failed
if defined NO_LAUNCH goto :done
start "" "!GAME!\启动养成版游戏.exe"
exit /b 0

:done
echo [local-mods] 诊断模式：不启动游戏。
exit /b 0

:failed
echo.
echo [中止] 改动没有应用成功，游戏未启动。按任意键关闭。
pause
exit /b 1

:pick
echo 6 层内没找到游戏自带的 Python，请选择游戏根目录（含 python 与 data\gateway）...
for /f "usebackq delims=" %%R in (`powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description='选择养成版根目录（含 python 与 data\gateway）'; if($d.ShowDialog() -eq 'OK'){ $d.SelectedPath }"`) do set "PICKED=%%R"
if defined PICKED if exist "!PICKED!\python\python.exe" echo !PICKED!>"%HINT%"
if defined PICKED if exist "!PICKED!\python\python.exe" set "PY=!PICKED!\python\python.exe"
if defined PY goto :run

echo.
echo 没找到 python.exe，也没有选中游戏目录。
echo 请把本工具放到游戏的 work\ 下，或安装 Python 3 后重试。
pause
exit /b 1
