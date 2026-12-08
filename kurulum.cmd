@echo off
rem Ders programi planlayicisi - Windows kurulumu.
rem Cift tiklayin ya da: kurulum.cmd [--kayittan] [--model AD] [--model-indir] [--sonuc-zip YOL] [--test-yok] [--sessiz]
rem kurulum.ps1'i PowerShell'in betik kisitina takilmadan calistirir. Ayrintilar: docs\KURULUM.md
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum.ps1" %*
set "KOD=%ERRORLEVEL%"
rem Cift tiklandiysa pencere kapanmadan once ciktiyi okuyabilmek icin bekle
if defined CI goto son
echo %CMDCMDLINE% | find /i "/c" >nul
if not errorlevel 1 pause
:son
exit /b %KOD%
