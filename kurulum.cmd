@echo off
rem Ders programi planlayicisi - Windows kurulumu.
rem Cift tiklayin ya da: kurulum.cmd [--kayittan] [--model AD] [--model-indir] [--sonuc-zip YOL] [--test-yok] [--sessiz]
rem kurulum.ps1'i PowerShell'in betik kisitina takilmadan calistirir. Ayrintilar: docs\KURULUM.md
setlocal
rem "cmd /c" ile baslatildiysa (cift tiklama da oyle baslar) kurulum.ps1, pencere kapanmadan once
rem ciktiyi okuyabilmek icin sonda bekleyip beklememeye bununla karar verir.
set "KURULUM_CMD_C="
echo %CMDCMDLINE% | find /i "/c" >nul
if not errorlevel 1 set "KURULUM_CMD_C=1"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum.ps1" %*
set "KOD=%ERRORLEVEL%"
if "%KOD%"=="9009" (
  echo Windows PowerShell bulunamadi; kurulum icin gerekir.
  pause
)
exit /b %KOD%
