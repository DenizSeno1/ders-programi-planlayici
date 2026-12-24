@echo off
rem Paneli acar: baslat.cmd   (Ollama'siz bilgisayarda: baslat.cmd --kayittan)
rem Diger secenekler: baslat.cmd --help
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto kurulumsuz
rem .venv baska bilgisayardan kopyalandiysa ya da kurulum yarida kaldiysa acilmaz; bastan soyle
".venv\Scripts\python.exe" -c "import sys, importlib.util as u; sys.exit(not all(map(u.find_spec, ('ortools', 'pydantic', 'openai', 'dotenv'))))" >nul 2>nul
if not "%ERRORLEVEL%"=="0" goto kurulumsuz
set "PYTHONUTF8=1"
chcp 65001 >nul
".venv\Scripts\python.exe" -m planlayici.panel %*
if "%ERRORLEVEL%"=="0" exit /b 0
pause
exit /b 1

:kurulumsuz
echo Bu bilgisayarda kurulum yapilmamis ya da yarida kalmis (klasor baska bir bilgisayardan
echo kopyalandiysa kurulum yeniden gerekir). Once kurulum.cmd'yi calistirin, sonra baslat.cmd'yi.
pause
exit /b 1
