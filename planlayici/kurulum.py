"""Kurulumun ortak adımları: .env, deney sonuçları, Ollama ve model, testler, son denetim.

Kurulum betikleri Python'u bulup sanal ortamı (.venv) kurduktan sonra bunu çağırır:

    kurulum.cmd  [seçenekler]     Windows
    ./kurulum.sh [seçenekler]     macOS / Linux

Betiklerin engellendiği bir bilgisayarda .venv elle kurulup doğrudan da çalıştırılabilir
(python -m planlayici.kurulum; docs/KURULUM.md, "Elle kurulum").

Seçenekler (iki betikte de aynı):

    --kayittan        Ollama'sız bilgisayar (ör. sunum): panel kayıttaki model cevaplarıyla çalışır
    --canli           canlı modele dön: .env'deki kayıttan oynatma ayarını kaldırır
    --model AD        canlı model (varsayılan gemma4:12b)
    --model-indir     model kurulu değilse sormadan indir (ollama pull, ~8 GB)
    --sonuc-zip YOL   deney sonuçlarının zip'i (verilmezse repo klasöründe ve İndirilenler'de aranır)
    --test-yok        testleri atla
    --sessiz          hiçbir şey sorma: model indirme, sistem ayarına dokunma (CI için)

Betik yeniden çalıştırılabilir: açılmış sonuçlara dokunmaz, var olan .env'de yalnızca seçenekle
istenen ayarı (--kayittan, --canli, --model) değiştirir.
"""

from __future__ import annotations

import argparse
import os
import re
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
# Kullanıcının bu bilgisayarda yazacağı komut (PowerShell bulunduğu klasördeki betiği .\ olmadan çalıştırmaz)
BETIK = r".\kurulum.cmd" if os.name == "nt" else "./kurulum.sh"


def baslik(metin: str) -> None:
    print(f"\n== {metin}")


EVET, HAYIR = ("e", "evet", "y", "yes"), ("h", "hayır", "hayir", "n", "no")


def sor(soru: str, sessiz: bool, varsayilan: bool = False, sorulamazsa: bool | None = None) -> bool:
    """Evet/hayır sorusu; Enter `varsayilan`ı seçer.

    Sessizken ya da konsol yokken (CI) soru sorulmaz: `sorulamazsa` döner (verilmezse `varsayilan`).
    Sistem ayarı gibi işler `sorulamazsa=False` ile sorulur: kimse "evet" demeden yapılmaz.
    Başka bir cevapta yeniden sorar: komutlar terminale topluca yapıştırılınca kurulumdan sonraki
    satır (ör. `.\\baslat.cmd`) soruya cevap olarak gelir.
    """
    cevapsiz = varsayilan if sorulamazsa is None else sorulamazsa
    if sessiz or not (sys.stdin and sys.stdin.isatty()):
        return cevapsiz
    while True:
        try:
            cevap = input(f"{soru} [{'E/h' if varsayilan else 'e/H'}] ").strip().lower()
        except EOFError:
            return cevapsiz
        if not cevap:
            return varsayilan
        if cevap in EVET + HAYIR:
            return cevap in EVET
        print(f"  \"{cevap}\" anlaşılmadı: evet için e, hayır için h yazın.")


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


def env_guncelle(istenen: dict[str, str], kok: Path = KOK) -> dict[str, str]:
    """Var olan .env'de yalnızca verilen ayarları değiştirir; gerisi olduğu gibi kalır.

    Döner: değişen ayarların eski değerleri.
    """
    env = kok / ".env"
    satirlar = env.read_text(encoding="utf-8-sig").splitlines()
    eski = {a: env_degeri(a, kok) for a in istenen}
    eski = {a: d for a, d in eski.items() if d != istenen[a]}
    for anahtar in eski:
        yeni = f"{anahtar}={istenen[anahtar]}"
        yerler = [i for i, s in enumerate(satirlar) if re.match(rf"\s*(export\s+)?{anahtar}\s*=", s)]
        for i in yerler:
            satirlar[i] = yeni
        if not yerler:
            satirlar.append(yeni)
    if eski:
        env.write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    return eski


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
        klasorler = [KOK, KOK.parent, ev / "Downloads", ev / "İndirilenler", ev / "Desktop", ev / "Masaüstü",
                     ev / "OneDrive" / "Desktop", ev / "OneDrive" / "Masaüstü"]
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


def konsol_metni(ham: bytes) -> str:
    """setx gibi eski Windows komutları konsolun OEM kod sayfasıyla (Türkçe Windows'ta 857) yazar.

    UTF-8 sayılırsa Türkçe harflerde kurulum çöker.
    """
    return ham.decode("oem" if os.name == "nt" else "utf-8", errors="replace").strip()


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
            r = subprocess.run(["setx", "OLLAMA_CONTEXT_LENGTH", str(BAGLAM)], capture_output=True)
            if r.returncode == 0:
                print("Ayarlandı. Ollama'yı kapatıp yeniden açın (görev çubuğundaki simge → Quit Ollama, "
                      "sonra Başlat menüsünden Ollama).")
            else:
                print(f"Ayarlanamadı: {konsol_metni(r.stderr)} Elle: setx OLLAMA_CONTEXT_LENGTH {BAGLAM}")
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


def ekran_karti_gb() -> float | None:
    """NVIDIA ekran kartının belleği (GB); nvidia-smi yoksa None."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, check=True)
        return max(float(s) for s in r.stdout.split()) / 1024
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def yeterlilik_uyarilari(model: str, kart: float | None, bos_disk: float) -> list[str]:
    """Bu bilgisayar modele yeter mi? İndirmeden önce söylenir (kart ve disk GB olarak)."""
    if model not in kontrol.MODEL_GB:
        return []
    dosya, bellek = kontrol.MODEL_GB[model]
    uyarilar = []
    if bos_disk < dosya + 2:
        uyarilar.append(f"UYARI: diskte {bos_disk:.0f} GB boş yer var; {model} yaklaşık {dosya:.0f} GB.")
    demo = f"Demo için kayıttan oynatma daha rahat: {BETIK} --kayittan"
    if kart is None:
        # Ölçüm (gemma4:12b, üç örnek istek): Ryzen 7 9800X3D'de 81–103 sn, RTX 5070 Ti'de 7–14 sn
        uyarilar.append(
            "UYARI: NVIDIA ekran kartı bulunamadı; model işlemcide çalışır ama yavaş: ekran kartıyla 10 saniye "
            f"süren bir plan, güçlü bir masaüstü işlemcide 1,5 dakika sürdü. {demo}"
        )
    elif kart < bellek + 1:
        uyarilar.append(
            f"UYARI: ekran kartının belleği {kart:.0f} GB; {model} yaklaşık {bellek:.0f} GB istiyor. Bir kısmı "
            f"işlemcide çalışır ve yavaşlar. {demo}"
        )
    return uyarilar


def ollama_adimi(model: str, model_indir: bool, sessiz: bool) -> bool:
    """Ollama'yı ve modeli hazırlar. Döner: model kurulu ve sunucu açık mı."""
    from planlayici.panel import islemler

    d = islemler.llm_durumu()
    ollama = ollama_yolu()
    if ollama:
        print(f"Ollama: {ollama}")
        baglam_adimi(sessiz)
    elif d["ulasilabilir"]:  # .env başka bir bilgisayardaki Ollama'yı gösteriyor
        print(f"LLM sunucusu: {d['base_url']}")
    else:
        print("Ollama kurulu değil. Canlı model için https://ollama.com/download adresinden kurun "
              "(Windows: winget install Ollama.Ollama), sonra kurulumu yeniden çalıştırın.")
        print(f"Ollama'sız da olur: panel kayıttaki model cevaplarıyla çalışır → {BETIK} --kayittan")
        return False
    if not d["ulasilabilir"]:
        print("Ollama kurulu ama sunucusu kapalı: Ollama'yı açıp kurulumu yeniden çalıştırın "
              "(ya da: python -m planlayici.kontrol --model-yukle).")
        return False
    if model in d["modeller"]:
        print(f"{model} kurulu.")
        return True
    print(f"{model} kurulu değil (kurulu modeller: {', '.join(d['modeller']) or 'yok'}).")
    if not ollama:
        print(f"Sunucunun çalıştığı bilgisayarda: ollama pull {model}")
        return False
    modeller = Path(os.environ.get("OLLAMA_MODELS") or Path.home())
    bos = shutil.disk_usage(modeller if modeller.exists() else Path.home()).free / 1e9
    # Mac'lerde bellek ortak; ayrı ekran kartı aranmaz
    kart = float("inf") if sys.platform == "darwin" else ekran_karti_gb()
    for uyari in yeterlilik_uyarilari(model, kart, bos):
        print(uyari)
    boyut = f", yaklaşık {kontrol.MODEL_GB[model][0]:.0f} GB" if model in kontrol.MODEL_GB else ""
    if model_indir or sor(f"{model} şimdi indirilsin mi? (ollama pull{boyut})", sessiz):
        r = subprocess.run([ollama, "pull", model])
        if r.returncode == 0:
            return True
        print(f"İndirilemedi. Ollama eskiyse güncelleyin (https://ollama.com/download), sonra: ollama pull {model}")
    else:
        print(f"Sonra indirmek için: ollama pull {model}")
    return False


def llm_var_mi() -> bool:
    """Bu bilgisayarda Ollama kurulu mu ya da .env'deki LLM sunucusuna ulaşılıyor mu?"""
    from planlayici.panel import islemler

    return ollama_yolu() is not None or islemler.llm_durumu()["ulasilabilir"]


# --- Ana akış -----------------------------------------------------------------------------------


def env_adimi(args: argparse.Namespace, kok: Path = KOK) -> None:
    """.env'i oluşturur ya da seçenekle açıkça istenen ayarı değiştirir."""
    yeni_model = args.model or ONERILEN_MODEL
    if env_olustur(args.kayittan, yeni_model, kok):
        print(f".env oluşturuldu: {'kayıttan oynatma (LLM_KAYIT=oynat)' if args.kayittan else yeni_model}.")
        return
    istenen = {"LLM_MODEL": args.model} if args.model else {}
    if args.kayittan:
        istenen["LLM_KAYIT"] = "oynat"
    elif args.canli:
        istenen |= {"LLM_KAYIT": "", "LLM_SAGLAYICI": "openai_uyumlu"}
        # .env.example elle kopyalandıysa bunlar boştur
        for anahtar, deger in (("LLM_MODEL", ONERILEN_MODEL), ("LLM_DUSUNME", "none")):
            if not env_degeri(anahtar, kok):
                istenen.setdefault(anahtar, deger)
    eski = env_guncelle(istenen, kok)
    for anahtar, onceki in eski.items():
        print(f".env: {anahtar}={istenen[anahtar]} (önceki: {onceki or 'boş'})")
    if not eski:
        print(".env zaten var; dokunulmadı.")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        # Satır satır yaz: alt süreçlerin (pytest, ollama pull) çıktısıyla sıra karışmasın
        sys.stdout.reconfigure(errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(prog="kurulum", description=__doc__.splitlines()[0])
    kip = ap.add_mutually_exclusive_group()
    kip.add_argument("--kayittan", action="store_true", help="Ollama'sız bilgisayar: kayıttan oynatma")
    kip.add_argument("--canli", action="store_true", help="canlı modele dön (kayıttan oynatma ayarını kaldırır)")
    ap.add_argument("--model", default=None, help=f"canlı model (varsayılan {ONERILEN_MODEL})")
    ap.add_argument("--model-indir", action="store_true", help="model yoksa sormadan indir")
    ap.add_argument("--sonuc-zip", default=None, help="deney sonuçlarının zip'i")
    ap.add_argument("--test-yok", action="store_true", help="testleri atla")
    ap.add_argument("--sessiz", action="store_true", help="soru sorma, model indirme, sistem ayarına dokunma")
    args = ap.parse_args(argv)
    os.chdir(KOK)

    baslik(".env (ayarlar)")
    try:
        env_adimi(args)
    except (OSError, UnicodeDecodeError) as e:
        print(f".env okunamadı ya da yazılamadı: {e}\n.env'i silip betiği yeniden çalıştırın; yenisini oluşturur.")
        return 1
    kayittan = env_degeri("LLM_KAYIT").lower() == "oynat"
    model = env_degeri("LLM_MODEL") or ONERILEN_MODEL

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
    if not kayittan and not args.canli and not llm_var_mi() and sor(
        "Bu bilgisayarda Ollama yok. Panel, gerçek modelin kaydedilmiş cevaplarıyla açılsın mı? "
        f"(sonra {BETIK} --canli ile canlı modele dönülür)", args.sessiz, varsayilan=True, sorulamazsa=False,
    ):
        env_guncelle({"LLM_KAYIT": "oynat"})
        kayittan = True
    if kayittan:
        os.environ["LLM_KAYIT"] = "oynat"  # sondaki denetim de yeni ayarı görsün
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
    baslat = r".\baslat.cmd" if os.name == "nt" else "./baslat.sh"
    if kayittan:
        print(f"Panel: {baslat}   (kayıttan oynatma; canlı modele geçmek için: {BETIK} --canli)")
    else:
        print(f"Panel: {baslat}   (Ollama'sız bir bilgisayarda: {baslat} --kayittan)")
    print("Ayrıntılar ve sorun giderme: docs/KURULUM.md")
    return 1 if hata else 0


if __name__ == "__main__":
    raise SystemExit(main())
