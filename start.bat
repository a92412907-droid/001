@echo off
rem Keep this file pure ASCII: cmd.exe parses .bat with the system codepage,
rem and UTF-8 Chinese text breaks the line structure. All Chinese messages
rem live in launch.ps1, which PowerShell reads correctly.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1"
if errorlevel 1 pause
