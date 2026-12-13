@echo off
start "Connect Google Drive" /D "%~dp0." "%ComSpec%" /d /k powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\connect-google-drive.ps1"
