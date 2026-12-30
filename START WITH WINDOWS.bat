@echo off
cd /d "%~dp0"
set "OUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Pie Menu.bat"
> "%OUT%" echo @start "" /d "%~dp0." pythonw pie.py
echo Pie Menu will now start with Windows. To undo, delete:
echo "%OUT%"
pause
