@echo off
setlocal
cd /d "%~dp0"
"runtime\python\python.exe" -I -B -X utf8 scripts\build.py
if errorlevel 1 goto bad
echo Release created in dist
pause
exit /b 0
:bad
echo Build failed
pause
exit /b 1
