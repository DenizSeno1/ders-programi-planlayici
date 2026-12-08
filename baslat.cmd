@echo off
rem Paneli acar: baslat.cmd   (Ollama'siz bilgisayarda: baslat.cmd --kayittan)
rem Diger secenekler: baslat.cmd --help
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Once kurulumu yapin: kurulum.cmd
  pause
  exit /b 1
)
set "PYTHONUTF8=1"
chcp 65001 >nul
".venv\Scripts\python.exe" -m planlayici.panel %*
if errorlevel 1 pause
