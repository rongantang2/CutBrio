@echo off
setlocal
cd /d "%~dp0"
echo CutBrio ^| Windows x64
echo Setup downloads two FFmpeg archives from GitHub (~155 MB) unless cached.
echo Retry to resume. Verified blocks and completed archives are reused.
echo Read docs\Install.md for offline use. Close running CutBrio sessions first.
"runtime\python\python.exe" -I -B -X utf8 scripts\setup_media.py %*
if errorlevel 1 goto failed
echo OK - Run the self-test, then connect Codex. See README.zh-CN.md.
if "%~1"=="" pause
exit /b 0
:failed
echo Check docs\Install.md and retry.
if "%~1"=="" pause
exit /b 1
