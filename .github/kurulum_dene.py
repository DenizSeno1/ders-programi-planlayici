"""Kurulumu başka bir bilgisayardaymış gibi dener. CI'ın "Kurulum betiği" işi bunu her sistemde çalıştırır.

    python .github/kurulum_dene.py

Repoyu git'siz (GitHub'dan zip indirilmiş gibi), adında boşluk, Türkçe harf ve & olan geçici bir klasöre
kopyalar ve gerçek betiklerle şunları denetler:

1. kurulum yapılmadan baslat ne yapılacağını söylüyor,
2. kurulum testlerle birlikte tamamlanıyor, demo kaydının bütün akışları oynuyor,
3. panel baslat ile açılıyor, örnek istekleri planlıyor ve ağdaki başka bilgisayara açılabiliyor,
4. --canli, --model ve --kayittan var olan .env'i değiştiriyor,
5. başka bilgisayardan kopyalanmış .venv fark ediliyor ve internetsiz onarılıyor,
6. PowerShell betikleri engelliyken (okul bilgisayarı) KURULUM.md'deki "Elle kurulum" adımları yetiyor.

Panelin ağa açılması ve PowerShell'in engellenmesi yalnızca GitHub Actions'ta denenir: ilki güvenlik duvarı
izni ister, ikincisi sistem ilkesini değiştirir.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"
GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"
KURULUM, BASLAT = ("kurulum.cmd", "baslat.cmd") if WINDOWS else ("kurulum.sh", "baslat.sh")
VENV_PY = Path(".venv", "Scripts", "python.exe") if WINDOWS else Path(".venv", "bin", "python")
PORT = "8940"


def adim(metin: str) -> None:
    print(f"\n##### {metin}", flush=True)


def dogrula(kosul: bool, metin: str) -> None:
    if not kosul:
        raise SystemExit(f"BAŞARISIZ: {metin}")
    print(f"##### tamam: {metin}", flush=True)


def kos(klasor: Path, *komut, **ortam: str) -> tuple[int, str]:
    """Komutu çalıştırır; çıktısını gösterir ve döndürür. Klavye bağlı değildir (pause beklemez)."""
    r = subprocess.run(
        [str(k) for k in komut], cwd=klasor, env=os.environ | ortam,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    cikti = r.stdout.decode("utf-8", errors="replace")
    print(cikti.rstrip(), flush=True)
    return r.returncode, cikti


def kopyala(hedef: Path) -> None:
    """İzlenen ve yeni (henüz commit'lenmemiş) dosyalar; .env, .venv, sonuclar gibi yok sayılanlar gelmez."""
    dosyalar = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8").split("\0")
    for ad in filter(None, dosyalar):
        if (REPO / ad).is_file():
            (hedef / ad).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / ad, hedef / ad)


def env(klasor: Path) -> dict[str, str]:
    satirlar = (klasor / ".env").read_text(encoding="utf-8").splitlines()
    return dict(s.split("=", 1) for s in satirlar if "=" in s and not s.startswith("#"))


def iste(adres: str, veri: dict | None = None) -> dict:
    ac = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    govde = None if veri is None else json.dumps(veri).encode("utf-8")
    with ac(urllib.request.Request(adres, data=govde, headers={"Content-Type": "application/json"}), timeout=60) as y:
        return json.loads(y.read().decode("utf-8"))


def paneli_dene(klasor: Path, *secenek: str) -> None:
    """Paneli baslat ile açar, yazdığı her adresten örnek istekleri planlatır, kapatır."""
    gunluk = klasor.parent / "panel.txt"
    with open(gunluk, "wb") as g:
        p = subprocess.Popen(
            [str(klasor / BASLAT), "--acma", "--port", PORT, *secenek], cwd=klasor.parent,
            env=os.environ | {"PYTHONUNBUFFERED": "1"}, stdin=subprocess.DEVNULL, stdout=g, stderr=subprocess.STDOUT,
        )
    try:
        metin, son = "", time.monotonic() + 120
        while "Durdurmak için" not in metin and p.poll() is None and time.monotonic() < son:
            time.sleep(0.3)
            metin = gunluk.read_text(encoding="utf-8", errors="replace")
        print(metin.rstrip(), flush=True)
        adresler = re.findall(r"(?:çalışıyor|bilgisayardan): (http://\S+)", metin)
        dogrula(len(adresler) == (2 if "--host" in secenek else 1), "panel açıldı ve adresini yazdı")
        for adres in adresler:
            durum = iste(adres + "/api/durum")
            dogrula(durum["llm"]["kayit"]["kip"] == "oynat", f"{adres} cevap veriyor, kayıttan oynatma açık")
            is_no = iste(adres + "/api/planla", {"bolum": 1, "istekler": durum["ornek_istekler"]["1"]})["is"]
            while (is_ := iste(f"{adres}/api/is/{is_no}"))["durum"] == "calisiyor":
                time.sleep(0.2)
            dogrula(is_["durum"] == "bitti" and is_["sonuc"]["cozum"]["durum"] == "cozuldu", "örnek istekler planlandı")
    finally:
        if WINDOWS:  # cmd.exe ve başlattığı Python birlikte
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            p.terminate()
        p.wait(30)


def venv_boz(klasor: Path) -> None:
    """.venv başka bir bilgisayardan kopyalanmış gibi olur: gösterdiği Python burada yoktur."""
    if WINDOWS:
        ayar = klasor / ".venv" / "pyvenv.cfg"
        metin = re.sub(r"(?m)^(home|executable) = .*$", r"\1 = C:/olmayan", ayar.read_text(encoding="utf-8"))
        ayar.write_text(metin, encoding="utf-8")
    else:
        for py in (klasor / ".venv" / "bin").glob("python*"):
            py.unlink()
            py.symlink_to("/olmayan/python3")


def betikleri_engelle(engelle: bool) -> None:
    """Okul ve iş yeri bilgisayarlarındaki ilke: PowerShell betikleri hiç çalışmaz (yalnızca GitHub Actions)."""
    import winreg

    yol = r"SOFTWARE\Policies\Microsoft\Windows\PowerShell"
    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, yol, 0, winreg.KEY_SET_VALUE) as anahtar:
        if engelle:
            winreg.SetValueEx(anahtar, "EnableScripts", 0, winreg.REG_DWORD, 0)
        else:
            winreg.DeleteValue(anahtar, "EnableScripts")


def dene(gecici: Path) -> None:
    k = gecici / "Göktuğ İşeri & ekip (ödev)" / "ders programı"
    kopyala(k)
    print(f"Klasör: {k}")

    adim("1. Kurulumdan önce baslat")
    kod, cikti = kos(gecici, k / BASLAT, "--acma")
    dogrula(kod == 1 and KURULUM in cikti, "baslat önce kurulum gerektiğini söylüyor")

    adim("2. Kurulum (Ollama'sız, testlerle)")
    kod, _ = kos(gecici, k / KURULUM, "--kayittan", "--sessiz")
    dogrula(kod == 0 and env(k)["LLM_KAYIT"] == "oynat", "kurulum tamamlandı, kayıttan oynatmaya ayarlı")
    kod, _ = kos(k, k / VENV_PY, "-m", "planlayici.llm.kayit", "--denetle")
    dogrula(kod == 0, "demo kaydının bütün akışları oynuyor")

    adim("3. Panel")
    paneli_dene(k, *(("--host", "0.0.0.0") if GITHUB else ()))

    adim("4. Yeniden kurulum: .env ayarları")
    if WINDOWS and shutil.which("pwsh"):  # PowerShell 7'den çalıştırılınca da
        def yeniden(*secenek: str) -> tuple[int, str]:
            return kos(k, "pwsh", "-NoProfile", "-Command", rf".\{KURULUM} {' '.join(secenek)}; exit $LASTEXITCODE")
    else:
        def yeniden(*secenek: str) -> tuple[int, str]:
            return kos(gecici, k / KURULUM, *secenek)
    kod, _ = yeniden("--canli", "--model", "deneme:1b", "--sessiz", "--test-yok")
    dogrula(kod == 0 and env(k)["LLM_KAYIT"] == "" and env(k)["LLM_MODEL"] == "deneme:1b", "--canli ve --model")
    kod, _ = yeniden("--kayittan", "--sessiz", "--test-yok")
    dogrula(kod == 0 and env(k)["LLM_KAYIT"] == "oynat" and env(k)["LLM_MODEL"] == "deneme:1b", "--kayittan")

    adim("5. Başka bilgisayardan kopyalanmış .venv, internet yok")
    paketler, internetsiz = gecici / "paketler", {}
    if "PIP_NO_INDEX" not in os.environ:
        kod, _ = kos(k, k / VENV_PY, "-m", "pip", "download", "--quiet", "-r", "requirements.txt", "-d", paketler)
        dogrula(kod == 0, "paketler bir klasöre indirildi")
        internetsiz = {"PIP_NO_INDEX": "1", "PIP_FIND_LINKS": paketler.as_uri()}
    venv_boz(k)
    kod, cikti = kos(gecici, k / BASLAT, "--acma")
    dogrula(kod == 1 and KURULUM in cikti, "baslat kurulumun yenilenmesi gerektiğini söylüyor")
    kod, cikti = kos(gecici, k / KURULUM, "--sessiz", "--test-yok", **internetsiz)
    dogrula(kod == 0 and "yeniden oluşturuluyor" in cikti, "kurulum .venv'i onardı")

    adim("6. Elle kurulum")
    if WINDOWS and GITHUB:
        betikleri_engelle(True)
        try:
            kod, cikti = kos(gecici, k / KURULUM, "--kayittan", "--sessiz", "--test-yok")
        finally:
            betikleri_engelle(False)
        dogrula(kod != 0 and "Elle kurulum" in cikti, "PowerShell engelliyken kurulum.cmd elle kurulumu gösteriyor")
    shutil.rmtree(k / ".venv")
    (k / ".env").unlink()
    for komut in (
        (sys.executable, "-m", "venv", ".venv"),
        (k / VENV_PY, "-m", "pip", "install", "--quiet", "-r", "requirements.txt"),
        (k / VENV_PY, "-m", "planlayici.kurulum", "--kayittan", "--sessiz", "--test-yok"),
    ):
        kod, _ = kos(k, *komut, **internetsiz)
        dogrula(kod == 0, " ".join(str(p) for p in komut[1:]))
    paneli_dene(k)


def main() -> None:
    sys.stdout.reconfigure(errors="replace")
    gecici = Path(tempfile.mkdtemp(prefix="kurulum-", dir=os.environ.get("RUNNER_TEMP")))
    try:
        dene(gecici)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    print("\nKurulum denemesinin bütün adımları geçti.")


if __name__ == "__main__":
    main()
