@echo off
setlocal
cd /d "%~dp0"
set "CUTBRIO_FFMPEG_DIR="
set "DEMO=Demo-%RANDOM%-%RANDOM%"
CutBrio.exe doctor
if errorlevel 1 goto bad
CutBrio.exe demo "%DEMO%"
if errorlevel 1 goto bad
echo OK - Open %DEMO%\Demo.mp4 and %DEMO%\frame.png
pause
exit /b 0
:bad
echo Self-test failed
pause
exit /b 1
