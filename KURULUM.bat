@echo off
setlocal
set "APPDIR=%~dp0"
if not exist "%APPDIR%.venv\Scripts\python.exe" (
 py -3.13 -m venv "%APPDIR%.venv"
 if errorlevel 1 goto failed
)
"%APPDIR%.venv\Scripts\python.exe" -m pip install -r "%APPDIR%requirements-lock.txt"
if errorlevel 1 goto failed
"%APPDIR%.venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed
echo Kurulum tamam. BASLAT.bat ile acin.
exit /b 0
:failed
echo Kurulum tamamlanamadi. README.md dosyasini kontrol edin.
pause
exit /b 1
