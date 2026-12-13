@echo off
rem Use a real console even when launched from VS Code's Code Runner output panel.
start "APOE Photobooth" /D "%~dp0." "%ComSpec%" /d /k powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-studio.ps1"
if errorlevel 1 exit /b %errorlevel%
echo Photobooth is starting in its own window.
echo Once it says READY, open http://127.0.0.1:8121/
