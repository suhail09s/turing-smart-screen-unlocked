@echo off
cd /d "%~dp0"
start "USB Dashboard Controls" /b pythonw "%~dp0dashboard_control.py" --start
