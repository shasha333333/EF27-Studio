@echo off
rem 教练修改器启动器：逻辑与加卡器一致（root-path.txt → 往上 6 层找 python → 弹窗选目录 → 记住）
rem 注意：if/for/goto 的写法不要用括号块包多行，cmd 解析容易出岔子（加卡器踩过）
setlocal enabledelayedexpansion
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
set "APP=%~dp0app\coach_editor.py"
set "HINT=%~dp0app\root-path.txt"
set "PYW="

rem 1) 上次记住的游戏根：%HINT% 里是完整路径
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "!ROOT!\python\pythonw.exe" set "PYW=!ROOT!\python\pythonw.exe"

rem 2) 从本目录往上最多 6 层找 python\pythonw.exe
if not defined PYW if exist "%~dp0python\pythonw.exe" set "PYW=%~dp0python\pythonw.exe"
if not defined PYW if exist "%~dp0..\python\pythonw.exe" set "PYW=%~dp0..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\python\pythonw.exe" set "PYW=%~dp0..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\..\python\pythonw.exe"
if not defined PYW if exist "%~dp0..\..\..\..\..\python\pythonw.exe" set "PYW=%~dp0..\..\..\..\..\python\pythonw.exe"

rem 3) 找到了就启动（-I -B：隔离环境、不写 pyc；不能加 -S，否则 PIL 没了头像会解码失败）
if defined PYW start "" "!PYW!" -I -B "%APP%"
if defined PYW exit /b 0

rem 4) 都没找到：弹窗让用户选游戏根目录，记住路径，再启动
echo 6 层内没找到游戏自带的 Python，请选择游戏根目录（含 python 与 data\gateway）...
for /f "usebackq delims=" %%R in (`powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description='选择养成版根目录（含 python 与 data\gateway）'; if($d.ShowDialog() -eq 'OK'){ $d.SelectedPath }"`) do set "PICKED=%%R"
if defined PICKED if exist "!PICKED!\python\pythonw.exe" echo !PICKED!>"%HINT%"
if defined PICKED if exist "!PICKED!\python\pythonw.exe" set "PYW=!PICKED!\python\pythonw.exe"
if defined PYW start "" "!PYW!" -I -B "%APP%"
if defined PYW exit /b 0

echo.
echo 没找到 pythonw.exe，也没有选中游戏目录。
echo 请把本工具放到游戏的 work\ 下，或安装 Python 3 后重试。
pause
exit /b 1
