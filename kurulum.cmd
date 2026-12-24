@echo off
rem Ders programi planlayicisi - Windows kurulumu.
rem Cift tiklayin ya da: kurulum.cmd [--kayittan] [--canli] [--model AD] [--model-indir] [--sonuc-zip YOL] [--test-yok] [--sessiz]
rem kurulum.ps1'i PowerShell'in betik kisitina takilmadan calistirir. Ayrintilar: docs\KURULUM.md
setlocal
if not exist "%~dp0kurulum.ps1" (
  echo kurulum.ps1 bulunamadi. Bu dosyayi zip'in icinden calistirdiysaniz once zip'i cikarin:
  echo zip'e sag tiklayin, "Tumunu ayikla" deyin, acilan klasordeki kurulum.cmd'ye cift tiklayin.
  pause
  exit /b 1
)
rem PowerShell 7'den calistirilinca onun modul yolu Windows PowerShell'i sasirtmasin
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum.ps1" %*
set "KOD=%ERRORLEVEL%"
rem kurulum.ps1 kendi hatalarinda 2 ile cikar ve ne yapilacagini yazar. Baska bir kod, betigin hic
rem calisamadigini gosterir (ornegin okul ya da is yeri PowerShell betiklerini engellemis).
if "%KOD%"=="0" exit /b 0
if "%KOD%"=="2" exit /b 2
rem Ctrl+C ile durduruldu
if "%KOD%"=="-1073741510" exit /b %KOD%
echo.
echo Kurulum betigi calisamadi (kod %KOD%). Bu bilgisayarda PowerShell betikleri engellenmis olabilir.
echo Betiksiz kurulum birkac komut: docs\KURULUM.md, "Elle kurulum".
pause
exit /b %KOD%
