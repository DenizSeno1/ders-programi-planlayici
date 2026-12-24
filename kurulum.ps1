# Ders programı planlayıcısı · Windows kurulumu
#
# Çift tıklanan kurulum.cmd bunu çalıştırır. Seçenekler (kurulum.cmd'ye aynen verilir):
#   --kayittan        Ollama'sız bilgisayar (ör. sunum): panel kayıttaki model cevaplarıyla çalışır
#   --canli           canlı modele dön: .env'deki kayıttan oynatma ayarını kaldırır
#   --model AD        canlı model (varsayılan gemma4:12b)
#   --model-indir     model kurulu değilse sormadan indir (ollama pull)
#   --sonuc-zip YOL   deney sonuçlarının zip'i (verilmezse repo klasöründe ve İndirilenler'de aranır)
#   --test-yok        testleri atla
#   --sessiz          hiçbir şey sorma: Python'u ve modeli indirme, sistem ayarına dokunma (CI)
#
# Bu betik Python 3.12–3.14'ü bulur (3.15 için OR-Tools paketi henüz yok), .venv'i kurar ve paketleri
# yükler; gerisini (.env, deney sonuçları, Ollama, testler, denetim) python -m planlayici.kurulum yapar.
# Yeniden çalıştırılabilir. Ayrıntılar ve sorun giderme: docs/KURULUM.md
#
# Not: Türkçe karakterler için bu dosya UTF-8 BOM'lu kaydedilmelidir (Windows PowerShell 5.1).

$ErrorActionPreference = "Continue"
$Kok = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $Kok
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$env:PYTHONUTF8 = "1"
$Sessiz = $args -contains "--sessiz"

function Write-Adim([string]$Metin) { Write-Host ""; Write-Host "== $Metin" -ForegroundColor Cyan }
function Write-Uyari([string]$Metin) { Write-Host "UYARI: $Metin" -ForegroundColor Yellow }
function Write-Hata([string]$Metin) { Write-Host "HATA: $Metin" -ForegroundColor Red }

# Dosya Gezgini'nden çift tıklanınca pencere iş bitince kapanır; çıktı okunabilsin diye sonda beklenir.
# Çift tıklama: kurulum.cmd'yi çalıştıran cmd.exe "/c" ile başlamış ve onu explorer.exe başlatmış.
# PowerShell'den, açık bir cmd penceresinden ya da CI'da çalıştırılınca beklenmez.
function Test-CiftTiklama {
    if ($env:CI) { return $false }
    try {
        $ben = Get-CimInstance Win32_Process -Filter "ProcessId=$PID" -ErrorAction Stop
        $cmd = Get-CimInstance Win32_Process -Filter "ProcessId=$($ben.ParentProcessId)" -ErrorAction Stop
        $ust = Get-CimInstance Win32_Process -Filter "ProcessId=$($cmd.ParentProcessId)" -ErrorAction Stop
        return ($cmd.Name -eq "cmd.exe") -and ($cmd.CommandLine -match '\s/c\s') -and ($ust.Name -eq "explorer.exe")
    } catch { return $false }
}

# Çıkış kodu: 0 tamam, 2 bu betiğin açıkladığı bir hata. 1'i PowerShell'in kendisi de verir (ör. betikler
# ilkeyle engelliyken); kurulum.cmd başka bir kod görürse betiğin hiç çalışamadığını anlar.
function Exit-Kurulum([int]$Kod) {
    if (Test-CiftTiklama) {
        Write-Host ""
        Read-Host "Pencereyi kapatmak için Enter'a basın" | Out-Null
    }
    exit $Kod
}

# Kurulum soruları: Enter ve --sessiz "hayır" sayılır; "evet" denmeden hiçbir şey kurulmaz. Başka bir
# cevapta yeniden sorar: komutlar topluca yapıştırılınca sonraki satır soruya cevap olarak gelir
function Read-Evet([string]$Soru) {
    if ($Sessiz) { return $false }
    while ($true) {
        $cevap = Read-Host "$Soru [e/H]"
        if ([string]::IsNullOrWhiteSpace($cevap)) { return $false }
        $c = $cevap.Trim().ToLowerInvariant()
        if (@("e", "evet", "y", "yes") -contains $c) { return $true }
        if (@("h", "hayır", "hayir", "n", "no") -contains $c) { return $false }
        Write-Host "  `"$c`" anlaşılmadı: evet için e, hayır için h yazın."
    }
}

# Python'un sürümü, türü (win-amd64 vb.) ve gerçek yolu; çalışmıyorsa (Microsoft Store kısayolu vb.) $null
function Get-PythonBilgisi([string]$Exe, [string[]]$OnArg) {
    try {
        $cikti = & $Exe @OnArg -c "import sys, sysconfig; print('%d.%d|%s|%s' % (sys.version_info[0], sys.version_info[1], sysconfig.get_platform(), sys.executable))" 2>$null
    } catch { return $null }
    if ($LASTEXITCODE -ne 0 -or -not $cikti) { return $null }
    $parca = ([string](@($cikti)[-1])).Split("|")
    if ($parca.Count -ne 3) { return $null }
    try { $surum = [version]$parca[0] } catch { return $null }
    return @{ Surum = $surum; Tur = $parca[1].Trim(); Yol = $parca[2].Trim() }
}

# OR-Tools'un Windows paketi yalnızca 64 bit x64 Python için (win-amd64); 32 bit ve ARM64 Python olmaz
function Test-UygunPython($Bilgi) {
    return ($Bilgi -and $Bilgi.Surum -ge [version]"3.12" -and $Bilgi.Surum -lt [version]"3.15" -and $Bilgi.Tur -eq "win-amd64")
}

function Find-UygunPython {
    # Python'un yeni yükleyicisinde (Python install manager) "py" hiç Python yokken sormadan indirir; yalnızca arıyoruz
    $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = "false"
    $script:Uymayan = @()
    $adaylar = @()  # .NET nesnesi değil: PowerShell'in kısıtlı kipinde de çalışsın
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($s in @("3.14", "3.13", "3.12")) { $adaylar += , @("py", "-$s") }
    }
    foreach ($k in @("python3.14", "python3.13", "python3.12", "python", "python3")) {
        if (Get-Command $k -ErrorAction SilentlyContinue) { $adaylar += , @($k) }
    }
    foreach ($a in $adaylar) {
        $on = @()
        if ($a.Count -gt 1) { $on = @($a[1..($a.Count - 1)]) }
        $p = Get-PythonBilgisi $a[0] $on
        if (Test-UygunPython $p) { return $p }
        if ($p) { $script:Uymayan += "Python $($p.Surum) ($($p.Tur))" }
    }
    return $null
}

Write-Host "Ders programı planlayıcısı · Windows kurulumu" -ForegroundColor Cyan
Write-Host "Klasör: $Kok"
if ($Kok.Length -gt 80) {
    Write-Uyari "Klasör yolu uzun ($($Kok.Length) karakter). Windows'un 260 karakter sınırı OR-Tools'un yüklenmesini bozabiliyor; sorun çıkarsa repoyu C:\projeler\ders-programi-planlayici gibi kısa bir yola klonlayın."
}
if ($Kok -match "OneDrive") {
    Write-Uyari "Klasör OneDrive'da: .venv'in binlerce dosyası eşitlenir. C:\projeler gibi eşitlenmeyen bir klasör önerilir."
}

Write-Adim "Python 3.12–3.14"
$py = Find-UygunPython
if (-not $py) {
    Write-Uyari "64 bit (x64) Python 3.12, 3.13 ya da 3.14 bulunamadı (3.15 henüz desteklenmiyor: OR-Tools paketi yok)."
    if ($Uymayan) { Write-Host "Bulunan ama uymayan: $(($Uymayan | Select-Object -Unique) -join ', ')" }
    if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Read-Evet "Python 3.14 winget ile kurulsun mu? (python.org'un resmî paketi; lisansını kabul etmiş olursunuz)")) {
        winget install --exact --id Python.Python.3.14 --architecture x64 --scope user --accept-package-agreements --accept-source-agreements
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
        $py = Find-UygunPython
    }
}
if (-not $py) {
    Write-Hata "Uygun Python yok. https://www.python.org/downloads/ adresinden Python 3.14'ün 64 bit (x64) sürümünü kurun ('Add python.exe to PATH' kutusunu işaretleyin), sonra bu betiği yeniden çalıştırın."
    Exit-Kurulum 2
}
Write-Host "Python $($py.Surum): $($py.Yol)"

Write-Adim "Sanal ortam (.venv) ve paketler"
$Venv = Join-Path $Kok ".venv"
$VenvPy = Join-Path $Venv "Scripts\python.exe"
if (Test-Path -LiteralPath $VenvPy) {
    $v = Get-PythonBilgisi $VenvPy @()
    $pipVar = $false
    if (Test-UygunPython $v) {
        & $VenvPy -m pip --version *> $null
        $pipVar = ($LASTEXITCODE -eq 0)
    }
    if (-not $pipVar) {
        Write-Uyari ".venv uygun olmayan ya da bozuk bir Python'la kurulmuş; yeniden oluşturuluyor."
        Remove-Item -LiteralPath $Venv -Recurse -Force
    }
}
if (-not (Test-Path -LiteralPath $VenvPy)) {
    & $py.Yol -m venv $Venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $VenvPy)) {
        Write-Hata ".venv oluşturulamadı (yukarıdaki hataya bakın)."
        Exit-Kurulum 2
    }
    Write-Host ".venv oluşturuldu."
} else {
    Write-Host ".venv zaten var."
}
Write-Host "Paketler yükleniyor (ilk kurulumda OR-Tools, numpy, pandas gibi paketler internetten iner; birkaç dakika sürebilir)."
& $VenvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $Kok "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    Write-Hata "Paketler yüklenemedi. İnternet bağlantısını ve yukarıdaki hatayı kontrol edin; panel açıksa kapatın; 'path too long' hatasında repoyu C:\projeler gibi kısa bir yola taşıyın."
    Exit-Kurulum 2
}
Write-Host "Paketler hazır."

# OR-Tools, Visual C++ kitaplığını (MSVCP140.dll) sistemden bekler; yeni kurulmuş bir Windows'ta olmayabilir
function Test-VcKitapligi {
    & $VenvPy -c "import sys; from planlayici.kontrol import vc_kitapligi_var; sys.exit(0 if vc_kitapligi_var() else 3)"
    return ($LASTEXITCODE -ne 3)  # başka bir hatayı sondaki denetim açıklar
}
if (-not (Test-VcKitapligi)) {
    Write-Uyari "Microsoft Visual C++ kitaplığı (x64) bu bilgisayarda yok; OR-Tools onsuz yüklenemiyor."
    if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Read-Evet "winget ile kurulsun mu? (Microsoft'un resmî paketi; yönetici izni ister, lisansını kabul etmiş olursunuz)")) {
        winget install --exact --id Microsoft.VCRedist.2015+.x64 --accept-package-agreements --accept-source-agreements
    }
    if (-not (Test-VcKitapligi)) {
        Write-Hata "Visual C++ kitaplığı yok. https://aka.ms/vc14/vc_redist.x64.exe dosyasını indirip kurun, sonra bu betiği yeniden çalıştırın."
        Exit-Kurulum 2
    }
    Write-Host "Visual C++ kitaplığı kuruldu."
}

& $VenvPy -m planlayici.kurulum @args
if ($LASTEXITCODE -ne 0) { Exit-Kurulum 2 }
Exit-Kurulum 0
