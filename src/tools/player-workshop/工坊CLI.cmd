@echo off
setlocal
chcp 65001 >nul
set "PYTHONIOENCODING=utf-8"
set "HERE=%~dp0"
set "HINT=%HERE%root-path.txt"
set "PY="
if exist "%HINT%" set /p ROOT=<"%HINT%"
if defined ROOT if exist "%ROOT%\python\python.exe" set "PY=%ROOT%\python\python.exe"
if not defined PY if exist "%HERE%..\python\python.exe" set "PY=%HERE%..\python\python.exe"
if not defined PY if exist "%HERE%..\..\python\python.exe" set "PY=%HERE%..\..\python\python.exe"
if not defined PY (
  echo [workshop] python not found. Set root-path.txt to the game root, or place this folder under the game work folder.
  exit /b 1
)
"%PY%" -B "%HERE%app\lab\cli.py" %*
exit /b %errorlevel%
