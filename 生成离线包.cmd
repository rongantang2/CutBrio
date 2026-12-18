@echo off
setlocal
cd /d "%~dp0"
echo Create an offline ZIP for your own machines. Downloads ~155 MB unless cached.
"runtime\python\python.exe" -I -B -X utf8 scripts\setup_media.py --make-offline
set "result=%errorlevel%"
pause
exit /b %result%
