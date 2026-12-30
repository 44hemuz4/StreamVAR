@echo off
cd /d "%~dp0"
start "" wscript.exe //nologo "%~dp0START.vbs"
exit /b
