@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop-local.ps1" -Studio
if errorlevel 1 echo Photobooth could not finish. Read the message above.
pause
