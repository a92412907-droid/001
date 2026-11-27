@echo off
rem Admin console: the Streamlit workbench for generating topic essays.
rem Keep this file pure ASCII for the same reason as start.bat.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" -Streamlit
if errorlevel 1 pause
