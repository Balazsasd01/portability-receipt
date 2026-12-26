@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
where git >nul 2>nul || goto missing
where py >nul 2>nul
if errorlevel 1 (
  python examples\demo.py
) else (
  py -3 examples\demo.py
)
if errorlevel 1 goto missing
start "" "%CD%\demo-report\index.html"
exit /b 0
:missing
echo Demo failed. Check the message above and install Python 3.10+ and Git.
pause
exit /b 1
