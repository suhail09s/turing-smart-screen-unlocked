@echo off
cd /d "%~dp0"
if not exist "%~dp0display-output\dashboard.pid" (
    echo No dashboard worker is running.
    exit /b 0
)
type nul > "%~dp0display-output\dashboard.stop"
echo Stop requested. The USB port will be released after the current update.
