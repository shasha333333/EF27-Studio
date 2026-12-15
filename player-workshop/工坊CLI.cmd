@echo off
setlocal
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "HERE=%~dp0"
set "PY="
if exist "%HERE%..\..\python\python.exe" set "PY=%HERE%..\..\python\python.exe"
if not defined PY if exist "%HERE%..\..\..\python\python.exe" set "PY=%HERE%..\..\..\python\python.exe"
if not defined PY if exist "%HERE%..\..\..\..\python\python.exe" set "PY=%HERE%..\..\..\..\python\python.exe"
if not defined PY if exist "%HERE%..\..\..\..\..\python\python.exe" set "PY=%HERE%..\..\..\..\..\python\python.exe"
if not defined PY if exist "%HERE%..\..\..\..\..\..\python\python.exe" set "PY=%HERE%..\..\..\..\..\..\python\python.exe"
if defined PY goto run
echo [workshop] python\python.exe not found. Put this folder under the game work folder.
exit /b 1
:run
"%PY%" -B "%HERE%app\lab\cli.py" %*
exit /b %errorlevel%
