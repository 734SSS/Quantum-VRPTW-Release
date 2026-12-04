@echo off
setlocal
set "APPDIR=%~dp0"
if not exist "%APPDIR%.venv\Scripts\python.exe" (
 echo Once KURULUM.bat ile ayri Python ortamini kurun.
 pause
 exit /b 1
)
"%APPDIR%.venv\Scripts\python.exe" -B "%APPDIR%scripts\launch_dashboard.py"
if errorlevel 1 pause
endlocal
