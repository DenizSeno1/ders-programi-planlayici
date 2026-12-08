"""Kurulumun ortak adımları: .env, deney sonuçları, Ollama ve model, testler, son denetim.

Kendi başına değil, kurulum betikleri Python'u bulup sanal ortamı (.venv) kurduktan sonra çağırır:

    kurulum.cmd  [seçenekler]     Windows
    ./kurulum.sh [seçenekler]     macOS / Linux

Seçenekler (iki betikte de aynı):

    --kayittan        Ollama'sız bilgisayar (ör. sunum): panel kayıttaki model cevaplarıyla çalışır
    --model AD        canlı model (varsayılan gemma4:12b)
    --model-indir     model kurulu değilse sormadan indir (ollama pull, ~8 GB)
    --sonuc-zip YOL   deney sonuçlarının zip'i (verilmezse repo klasöründe ve İndirilenler'de aranır)
    --test-yok        testleri atla
    --sessiz          hiçbir şey sorma: model indirme, sistem ayarına dokunma (CI için)

Betik yeniden çalıştırılabilir: var olan .env'e ve açılmış sonuçlara dokunmaz.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from planlayici import kontrol

KOK = Path(__file__).resolve().parents[1]
ONERILEN_MODEL = "gemma4:12b"
BAGLAM = 8192
ZIP_KALIBI = "sonuclar_yedek_*.zip"


def baslik(metin: str) -> None:
    print(f"\n== {metin}")


def sor(soru: str, sessiz: bool, varsayilan: bool = False, sorulamazsa: bool | None = None) -> bool:
    """Evet/hayır sorusu; Enter `varsayilan`ı seçer.

    Sessizken ya da konsol yokken (CI) soru sorulmaz: `sorulamazsa` döner (verilmezse `varsayilan`).
    Sistem ayarı gibi işler `sorulamazsa=False` ile sorulur: kimse "evet" demeden yapılmaz.
    """
    if sessiz or not (sys.stdin and sys.stdin.isatty()):
        return varsayilan if sorulamazsa is None else sorulamazsa
    try:
        cevap = input(f"{soru} [{'E/h' if varsayilan else 'e/H'}] ").strip().lower()
    except EOFError:
        return varsayilan
    return varsayilan if not cevap else cevap[0] in ("e", "y")


# --- .env ---------------------------------------------------------------------------------------


def env_olustur(kayittan: bool, model: str, kok: Path = KOK) -> Path | None:
    """.env yoksa .env.example'dan oluşturur; varsa dokunmaz (None döner)."""
    env = kok / ".env"
    if env.exists():
        return None
    degerler = {
        "LLM_SAGLAYICI": "openai_uyumlu",
        "LLM_MODEL": model,
        "LLM_DUSUNME": "none",  # Faz 3–4 ölçümleri düşünme kapalıyla; hem hızlı hem daha doğru
        "LLM_KAYIT": "oynat" if kayittan else "",
    }
    satirlar = [f"# Kurulum betiği oluşturdu ({datetime.now():%Y-%m-%d}); .env.example'ın kopyası. Repoya GİRMEZ."]
    for satir in (kok / ".env.example").read_text(encoding="utf-8").splitlines():
        anahtar = satir.split("=", 1)[0].strip() if "=" in satir and not satir.lstrip().startswith("#") else None
        if anahtar in degerler:
            satir = f"{anahtar}={degerler.pop(anahtar)}"
        satirlar.append(satir)
    satirlar += [f"{k}={v}" for k, v in degerler.items()]  # örnekte olmayanlar sona
    env.write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    return env


def env_degeri(anahtar: str, kok: Path = KOK) -> str:
    try:
        from dotenv import dotenv_values

        return (dotenv_values(kok / ".env").get(anahtar) or "").strip()
    except (ImportError, OSError):
        return ""


# --- Deney sonuçları -----------------------------------------------------------------------------


def zip_bul(klasorler: list[Path] | None = None) -> Path | None:
    """En yeni sonuclar_yedek_*.zip (adındaki tarihe, sonra değiştirilme zamanına göre)."""
    if klasorler is None:
        ev = Path.home()
        klasorler = [KOK, KOK.parent, ev / "Downloads", ev / "İndirilenler", ev / "Desktop", ev / "Masaüstü"]
    adaylar = [z for k in klasorler if k.is_dir() for z in k.glob(ZIP_KALIBI)]
    return max(adaylar, key=lambda z: (z.name, z.stat().st_mtime), default=None)


def zip_ac(zip_yolu: Path, hedef: Path) -> tuple[int, int]:
    """Zip'i `hedef`e (sonuclar/) açar; zip içindeki 'sonuclar/' öneki atılır.

    Döner: (yeni dosya, zaten olan dosya). Klasörün dışına çıkan yollar reddedilir.
    """
    hedef = hedef.resolve()
    yeni = var = 0
    with zipfile.ZipFile(zip_yolu) as z:
        for bilgi in z.infolist():
            if bilgi.is_dir():
                continue
            ad = bilgi.filename.replace("\\", "/")
            ad = ad.removeprefix("sonuclar/")
            yol = (hedef / ad).resolve()
            if hedef not in yol.parents:
                raise ValueError(f"Zip'te sonuclar klasörünün dışına çıkan yol var: {bilgi.filename}")
            if yol.exists() and yol.stat().st_size == bilgi.file_size:
                var += 1
                continue
            yol.parent.mkdir(parents=True, exist_ok=True)
            with z.open(bilgi) as kaynak, open(yol, "wb") as h:
                shutil.copyfileobj(kaynak, h)
            yeni += 1
    return yeni, var


# --- Ollama -------------------------------------------------------------------------------------


def ollama_yolu() -> str | None:
    yol = shutil.which("ollama")
    if yol:
        return yol
    if os.name == "nt":
        aday = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    elif sys.platform == "darwin":
        aday = Path("/Applications/Ollama.app/Contents/Resources/ollama")
    else:
        return None
    return str(aday) if aday.exists() else None


def windows_baglam_ayari() -> str | None:
    """OLLAMA_CONTEXT_LENGTH'in kalıcı değeri (önce kullanıcı, sonra sistem)."""
    import winreg

    for kok, yol in (
        (winreg.HKEY_CURRENT_USER, "Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    ):
        try:
            with winreg.OpenKey(kok, yol) as anahtar:
                return str(winreg.QueryValueEx(anahtar, "OLLAMA_CONTEXT_LENGTH")[0]).strip()
        except OSError:
            continue
    return None


def baglam_yeterli(deger: str | None) -> bool:
    try:
        return int(deger or 0) >= BAGLAM
    except ValueError:
        return False


def baglam_adimi(sessiz: bool) -> None:
    if os.name == "nt":
        deger = windows_baglam_ayari()
        if baglam_yeterli(deger):
            print(f"OLLAMA_CONTEXT_LENGTH={deger}: bağlam penceresi yeterli.")
            return
        print(f"OLLAMA_CONTEXT_LENGTH {'yok' if deger is None else deger}: Ollama kısa bağlamla çalışırsa "
              "uzun istemleri sessizce kırpar ve yorumlar bozulur.")
        if sor(f"Kullanıcı ortam değişkeni OLLAMA_CONTEXT_LENGTH={BAGLAM} yapılsın mı?", sessiz,
               varsayilan=True, sorulamazsa=False):
            r = subprocess.run(["setx", "OLLAMA_CONTEXT_LENGTH", str(BAGLAM)], capture_output=True, text=True)
            if r.returncode == 0:
                print("Ayarlandı. Ollama'yı kapatıp yeniden açın (görev çubuğundaki simge → Quit Ollama, "
                      "sonra Başlat menüsünden Ollama).")
            else:
                print(f"Ayarlanamadı: {r.stderr.strip()}. Elle: setx OLLAMA_CONTEXT_LENGTH {BAGLAM}")
        else:
            print(f"Elle ayarlamak için: setx OLLAMA_CONTEXT_LENGTH {BAGLAM}  (sonra Ollama'yı yeniden başlatın)")
        return
    # macOS / Linux: sistem servisine dokunmuyoruz, yolu gösteriyoruz
    if baglam_yeterli(os.environ.get("OLLAMA_CONTEXT_LENGTH")):
        return
    if sys.platform == "darwin":
        print(f"Bağlam penceresi: Ollama uygulamasının ayarlarında Context length'i en az {BAGLAM} yapın "
              f"(ya da: launchctl setenv OLLAMA_CONTEXT_LENGTH {BAGLAM}; sonra Ollama'yı yeniden açın).")
    else:
        print(f"Bağlam penceresi: Ollama systemd servisiyse 'sudo systemctl edit ollama' ile [Service] altına "
              f"Environment=\"OLLAMA_CONTEXT_LENGTH={BAGLAM}\" ekleyip 'sudo systemctl restart ollama'.")


def ollama_adimi(model: str, model_indir: bool, sessiz: bool) -> bool:
    """Ollama'yı ve modeli hazırlar. Döner: model kurulu ve sunucu açık mı."""
    from planlayici.panel import islemler

    ollama = ollama_yolu()
    if not ollama:
        print("Ollama kurulu değil. Canlı model için https://ollama.com/download adresinden kurun "
              "(Windows: winget install Ollama.Ollama), sonra kurulumu yeniden çalıştırın.")
        print("Ollama'sız da olur: panel kayıttaki model cevaplarıyla çalışır → baslat --kayittan")
        return False
    print(f"Ollama: {ollama}")
    baglam_adimi(sessiz)
    d = islemler.llm_durumu()
    if not d["ulasilabilir"]:
        print("Ollama kurulu ama sunucusu kapalı: Ollama'yı açıp kurulumu yeniden çalıştırın "
              "(ya da: python -m planlayici.kontrol --model-yukle).")
        return False
    if model in d["modeller"]:
        print(f"{model} kurulu.")
        return True
    print(f"{model} kurulu değil (kurulu modeller: {', '.join(d['modeller']) or 'yok'}).")
    if model_indir or sor(f"{model} şimdi indirilsin mi? (ollama pull, yaklaşık 8 GB)", sessiz):
        r = subprocess.run([ollama, "pull", model])
        if r.returncode == 0:
            return True
        print(f"İndirilemedi. Elle: ollama pull {model}")
    else:
        print(f"Sonra indirmek için: ollama pull {model}")
    return False


# --- Ana akış -----------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        # Satır satır yaz: alt süreçlerin (pytest, ollama pull) çıktısıyla sıra karışmasın
        sys.stdout.reconfigure(errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(prog="kurulum", description=__doc__.splitlines()[0])
    ap.add_argument("--kayittan", action="store_true", help="Ollama'sız bilgisayar: kayıttan oynatma")
    ap.add_argument("--model", default=ONERILEN_MODEL, help=f"canlı model (varsayılan {ONERILEN_MODEL})")
    ap.add_argument("--model-indir", action="store_true", help="model yoksa sormadan indir")
    ap.add_argument("--sonuc-zip", default=None, help="deney sonuçlarının zip'i")
    ap.add_argument("--test-yok", action="store_true", help="testleri atla")
    ap.add_argument("--sessiz", action="store_true", help="soru sorma, model indirme, sistem ayarına dokunma")
    args = ap.parse_args(argv)
    os.chdir(KOK)

    baslik(".env (ayarlar)")
    yeni = env_olustur(args.kayittan, args.model)
    if yeni:
        print(f".env oluşturuldu: {'kayıttan oynatma (LLM_KAYIT=oynat)' if args.kayittan else args.model}.")
    else:
        print(".env zaten var; dokunulmadı.")
        if args.kayittan and env_degeri("LLM_KAYIT") != "oynat":
            print("Not: .env'de LLM_KAYIT=oynat yok. Paneli 'baslat --kayittan' ile açın ya da .env'e ekleyin.")
    kayittan = args.kayittan or env_degeri("LLM_KAYIT") == "oynat"
    model = env_degeri("LLM_MODEL") or args.model

    baslik("Deney sonuçları")
    zip_yolu = Path(args.sonuc_zip).expanduser() if args.sonuc_zip else zip_bul()
    mevcut = len(list((KOK / "sonuclar").glob("*.json")))
    if zip_yolu is None and mevcut:
        print(f"sonuclar/ klasöründe {mevcut} sonuç dosyası var; {ZIP_KALIBI} bulunamadı, yeni dosya eklenmedi.")
    elif zip_yolu is None:
        print(f"{ZIP_KALIBI} bulunamadı: panelin Deney sonuçları sekmesi boş kalır (gerisi çalışır). Zip'i "
              "repo klasörüne koyup kurulumu yeniden çalıştırın ya da --sonuc-zip ile verin.")
    elif not zip_yolu.is_file():
        print(f"Zip bulunamadı: {zip_yolu}")
        return 1
    elif args.sonuc_zip or sor(f"{zip_yolu} sonuclar/ klasörüne açılsın mı?", args.sessiz, varsayilan=True):
        try:
            acilan, olan = zip_ac(zip_yolu, KOK / "sonuclar")
        except (zipfile.BadZipFile, ValueError, OSError) as e:
            print(f"Zip açılamadı: {e}")
            return 1
        print(f"{zip_yolu.name}: {acilan} dosya açıldı" + (f", {olan} dosya zaten vardı." if olan else "."))

    hazir = False
    baslik("Yerel LLM (Ollama)")
    if kayittan:
        print("Kayıttan oynatma: Ollama gerekmez. Panel kayıttaki model cevaplarını kullanır "
              "(veriler/demo_kaydi.json); yeni yazılan istekler için canlı model gerekir.")
    else:
        hazir = ollama_adimi(model, args.model_indir, args.sessiz)

    hata = 0
    if not args.test_yok:
        baslik("Testler")
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=KOK)
        if r.returncode != 0:
            print("Testlerden bazıları geçmedi; çıktıyı ekiple paylaşın.")
            hata += 1

    baslik("Kurulum denetimi")
    bulgular = kontrol.denetle(llmsiz=kayittan, model_yukle=hazir)
    hata += kontrol.yazdir(bulgular)

    baslik("Nasıl açılır")
    # PowerShell bulunduğu klasördeki betiği .\ olmadan çalıştırmaz; .\ cmd'de de çalışır
    baslat = r".\baslat.cmd" if os.name == "nt" else "./baslat.sh"
    if kayittan:
        print(f"Panel: {baslat}   (kayıttan oynatma; canlı modele geçmek için .env'deki LLM_KAYIT satırını silin)")
    else:
        print(f"Panel: {baslat}   (Ollama'sız bir bilgisayarda: {baslat} --kayittan)")
    print("Ayrıntılar ve sorun giderme: docs/KURULUM.md")
    return 1 if hata else 0


if __name__ == "__main__":
    raise SystemExit(main())
