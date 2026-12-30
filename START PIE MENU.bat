@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul || (echo Python is needed: https://www.python.org/downloads/ & pause & exit /b)
rem close any copy that is already running
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter 'Name like ''python%%''' | Where-Object { $_.CommandLine -match '\bpie\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
start "" pythonw pie.py
