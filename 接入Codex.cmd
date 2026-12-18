@echo off
setlocal
cd /d "%~dp0"
"runtime\python\python.exe" -I -B -X utf8 scripts\connect_codex.py
set "result=%errorlevel%"
pause
exit /b %result%
