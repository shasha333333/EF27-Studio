@echo off
chcp 65001 >nul
set PYTHONDONTWRITEBYTECODE=1
cd /d "%~dp0"
set PY=%~dp0..\..\python\python.exe
if "%~1"=="" goto help
"%PY%" -B cli.py %*
goto end
:help
"%PY%" -B cli.py --help
echo.
echo   examples:
echo     list what a period plays : cli.py info 0500/316
echo     list periods             : cli.py periods
echo     swap a period movie      : cli.py apply 0500/316 new.usm
echo     check installed          : cli.py status --scan
echo     roll back                : cli.py uninstall --all
:end
pause
