"""Kurulum denetimi: bu bilgisayarda proje çalışır mı?

    python -m planlayici.kontrol                 # hepsini denetle
    python -m planlayici.kontrol --model-yukle   # model bellekte değilse yükleyip bağlam penceresini de ölç
    python -m planlayici.kontrol --llmsiz        # LLM denetimlerini atla (ör. CI)

Python sürümünü, paketleri, çözücüyü, klasör yolunu, .env'i, yerel LLM'i (Ollama, model, bağlam
penceresi), demo kaydını ve deney sonuçlarını sırayla denetler; her sorun için ne yapılacağını
yazar. En az bir HATA varsa çıkış kodu 1'dir. Kurulum betikleri (kurulum.cmd, kurulum.sh) en sonda
bunu çalıştırır.
"""

from __future__ import annotations

import argparse
import importlib
import os
import platform
import subprocess
import sys
import sysconfig
import time
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
# OR-Tools 9.15'in hazır paketleri Python 3.9–3.14 için; 3.15 paketi henüz yok, 3.11 ve öncesini
# de projenin bazı bağımlılıkları desteklemiyor.
EN_ESKI_PYTHON = (3, 12)
EN_YENI_PYTHON = (3, 14)
PAKETLER = {  # içe aktarılan ad: dağıtım adı
    "ortools": "ortools",
    "pydantic": "pydantic",
    "openai": "openai",
    "dotenv": "python-dotenv",
    "pytest": "pytest",
}
# Windows'ta 260 karakter sınırı: .venv içindeki en uzun dosya yolu ~140 karakter; OR-Tools'un DLL'i
# uzun yolda yüklenemeyebiliyor. Bu uzunluğun üstündeki repo yolları için uyarılır.
UZUN_YOL = 80
VC_ADRESI = "https://aka.ms/vc14/vc_redist.x64.exe"
# Modelin dosyası ve 8192 bağlamla ekran kartında kapladığı bellek (GB; RTX 5070 Ti'de ölçüldü)
MODEL_GB = {"gemma4:12b": (8.0, 8.8), "qwen3.5:9b": (6.6, 6.5), "qwen3.5:4b": (3.3, 4.0), "qwen3.5:2b": (2.7, 3.2)}


@dataclass
class Bulgu:
    durum: str  # tamam | uyari | hata | bilgi
    baslik: str
    ayrinti: str = ""
    cozum: str = ""


def python_surumu(surum: tuple[int, int] | None = None, tur: str | None = None) -> Bulgu:
    surum = surum or sys.version_info[:2]
    tur = tur or sysconfig.get_platform()
    metin = f"Python {surum[0]}.{surum[1]}"
    if surum == tuple(sys.version_info[:2]):
        metin = f"Python {platform.python_version()} ({sys.executable})"
    if tur in ("win32", "win-arm64"):
        return Bulgu(
            "hata", f"{metin} · {tur}", "OR-Tools'un Windows paketi yalnızca 64 bit x64 Python için.",
            "python.org'dan Python 3.14'ün 64 bit (x64) sürümünü kurup kurulum.cmd'yi yeniden çalıştırın.",
        )
    if EN_ESKI_PYTHON <= surum <= EN_YENI_PYTHON:
        return Bulgu("tamam", metin)
    if surum > EN_YENI_PYTHON:
        return Bulgu(
            "hata", metin, "OR-Tools bu Python sürümü için henüz paket yayımlamadı; kurulum başarısız olur.",
            "Python 3.14 (ya da 3.13/3.12) kurup sanal ortamı onunla yeniden oluşturun. Kurulum betiği "
            "uygun sürümü kendisi seçer.",
        )
    return Bulgu("hata", metin, "Proje Python 3.12–3.14 ister.", "Python 3.14 kurun (python.org).")


def vc_kitapligi_var() -> bool:
    """OR-Tools'un Windows'ta sistemden beklediği Visual C++ kitaplığı (MSVCP140.dll) var mı?

    Paketin içinde gelmez, yeni kurulmuş bir Windows'ta da olmayabilir. kurulum.ps1 paketleri
    yükledikten sonra bunu sorar.
    """
    if os.name != "nt":
        return True
    import ctypes

    try:
        ctypes.WinDLL("msvcp140.dll")
    except OSError:
        return False
    return True


def paketler() -> Bulgu:
    surumler, sorunlar = [], []
    for modul, dagitim in PAKETLER.items():
        try:
            importlib.import_module(modul)
            surumler.append(f"{dagitim} {metadata.version(dagitim)}")
        except Exception as e:  # ImportError ya da DLL yüklenemedi (OSError)
            sorunlar.append(f"{dagitim}: {type(e).__name__}: {str(e)[:120]}")
    if sorunlar and not vc_kitapligi_var():
        return Bulgu(
            "hata", "Visual C++ kitaplığı yok (MSVCP140.dll)", "; ".join(sorunlar),
            f"OR-Tools bu kitaplığı sistemden bekler. {VC_ADRESI} dosyasını kurun ya da kurulum.cmd'yi "
            "yeniden çalıştırın (kurmayı sorar).",
        )
    if sorunlar:
        return Bulgu(
            "hata", "Paketler eksik ya da yüklenemiyor", "; ".join(sorunlar),
            "Kurulum betiğini yeniden çalıştırın (ya da sanal ortamda: python -m pip install -r "
            r"requirements.txt). Windows'ta DLL hatası sürerse repoyu C:\projeler gibi kısa bir yola taşıyın.",
        )
    return Bulgu("tamam", "Paketler", ", ".join(surumler))


def yol_uzunlugu(kok: Path = KOK, windows: bool | None = None) -> Bulgu | None:
    windows = os.name == "nt" if windows is None else windows
    n = len(str(kok))
    uyarilar = []
    if windows and n > UZUN_YOL:
        uyarilar.append(
            f"Yol {n} karakter: Windows'ta 260 karakter sınırı OR-Tools'un yüklenmesini bozabiliyor."
        )
    if "onedrive" in str(kok).lower():
        uyarilar.append("Klasör OneDrive'da: .venv'in binlerce dosyası eşitlenir, kurulum yavaşlar ve bozulabilir.")
    if uyarilar:
        return Bulgu(
            "uyari", "Proje klasörü", f"{kok}. " + " ".join(uyarilar),
            r"Repoyu C:\projeler\ders-programi-planlayici gibi kısa, eşitlenmeyen bir klasöre klonlayın."
            if windows else "Repoyu eşitlenmeyen bir klasöre klonlayın.",
        )
    return Bulgu("tamam", "Proje klasörü", str(kok)) if windows else None


def cozucu() -> Bulgu:
    try:
        from planlayici.alan import Bolum
        from planlayici.cozucu import coz

        t = time.perf_counter()
        bolum = Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")
        sonuc = coz(bolum, [])
        sure = time.perf_counter() - t
    except Exception as e:
        return Bulgu(
            "hata", "Çözücü çalışmadı", f"{type(e).__name__}: {str(e)[:200]}",
            "Önce paket sorunlarını giderin; sürerse kurulumu silip (.venv) yeniden kurun.",
        )
    if sonuc.durum != "cozuldu" or sonuc.program is None:
        return Bulgu("hata", "Çözücü örnek bölüm için program kuramadı", f"durum: {sonuc.durum}")
    sure_metni = f"{max(sure, 0.1):.1f}".replace(".", ",")
    return Bulgu(
        "tamam", f"Çözücü (OR-Tools CP-SAT): örnek bölümün programı {sure_metni} sn'de kuruldu",
        f"{len(sonuc.program.atamalar)} ders saati yerleşti",
    )


def ayarlar() -> tuple[Bulgu, dict | None]:
    """.env (ve ortam değişkenleri) üzerinden etkin LLM ayarları."""
    try:
        from planlayici.panel import islemler

        a = islemler.llm_ayarlari()  # .env'i ortama yükler
    except Exception as e:
        return Bulgu("hata", "Ayarlar okunamadı", f"{type(e).__name__}: {e}"), None
    env = KOK / ".env"
    ozet = (
        f"sağlayıcı {a['saglayici']}, model {a['model'] or '-'}, düşünme {a['dusunme']}"
        + (f", kayıt: {a['kayit']}" if a["kayit"] else "")
    )
    from planlayici.llm.kayit import KIPLER

    if a["kayit"] not in KIPLER:
        return Bulgu("hata", "LLM_KAYIT değeri tanınmadı", f"'{a['kayit']}'", "Boş, oynat ya da kaydet yazın."), a
    if not env.exists():
        return Bulgu(
            "bilgi", ".env yok: varsayılanlar kullanılıyor", ozet,
            "Canlı model için kurulum betiği .env'i oluşturur ya da .env.example'ı .env adıyla kopyalayın.",
        ), a
    if a["saglayici"] == "mock":
        return Bulgu(
            "uyari", ".env: LLM_SAGLAYICI=mock", f"{ozet}. Komut satırı LLM'i çağırmaz ve istekleri yok "
            "sayar; panel bundan etkilenmez.", "Canlı model için kurulum betiğini --canli ile çalıştırın.",
        ), a
    if a["saglayici"] == "openai_uyumlu" and not a["model"]:
        return Bulgu("hata", ".env: LLM_MODEL boş", ozet, "LLM_MODEL=gemma4:12b yazın."), a
    return Bulgu("tamam", ".env", ozet), a


def llm(a: dict, model_yukle: bool = False) -> list[Bulgu]:
    from planlayici.panel import islemler

    if a["kayit"] == "oynat":
        return [Bulgu("bilgi", "LLM_KAYIT=oynat: panel LLM'i çağırmıyor", "Ollama denetimi atlandı; demo kayıttan oynar.")]
    d = islemler.llm_durumu()
    if not d["ulasilabilir"]:
        return [Bulgu(
            "uyari", "Yerel LLM sunucusuna ulaşılamadı", d["hata"] or a["base_url"],
            "Ollama'yı açın (https://ollama.com/download). Ollama'sız bilgisayarda panel kayıttan oynatmayla "
            "çalışır: baslat --kayittan. LLM'siz kipler her durumda çalışır.",
        )]
    bulgular = [Bulgu("tamam", f"Yerel LLM sunucusu: {a['base_url']}", ", ".join(d["modeller"]) or "model yok")]
    model = a["model"] or islemler.ONERILEN_MODEL
    if model not in d["modeller"]:
        bulgular.append(Bulgu(
            "uyari", f"{model} kurulu değil", "",
            f"ollama pull {model}" + (
                " (yaklaşık {:.0f} GB indirir, ekran kartında yaklaşık {:.0f} GB ister; daha küçük kartta "
                "docs/KURULUM.md'ye bakın)".format(*MODEL_GB[model]) if model in MODEL_GB else ""
            ),
        ))
        return bulgular
    yuklu = {m["ad"]: m for m in d["yuklu"]}
    kok = islemler._ollama_kok(a["base_url"])
    if model not in yuklu and model_yukle and kok:
        try:
            # Boş istem modeli yalnızca belleğe yükler
            islemler._http_json(kok + "/api/generate", {"model": model, "prompt": "", "stream": False}, zaman_asimi=300)
            yuklu = {m["ad"]: m for m in islemler.llm_durumu()["yuklu"]}
        except (OSError, ValueError) as e:
            bulgular.append(Bulgu("uyari", f"{model} belleğe yüklenemedi", str(e)))
    m = yuklu.get(model)
    esik = islemler.ONERILEN_BAGLAM
    if m is None:
        bulgular.append(Bulgu(
            "bilgi", f"{model} kurulu, şu an bellekte değil",
            "Bağlam penceresi ancak model yüklüyken okunabiliyor.", "python -m planlayici.kontrol --model-yukle",
        ))
    elif not m.get("baglam"):
        bulgular.append(Bulgu("bilgi", f"{model} bellekte", "Ollama bağlam penceresini bildirmedi (eski sürüm olabilir)."))
    elif m["baglam"] < esik:
        bulgular.append(Bulgu(
            "hata", f"Bağlam penceresi kısa: {model} {m['baglam']} token",
            "Ayrıştırıcının istemi uzun; kısa pencerede Ollama istemi hata vermeden kırpar ve yorumlar bozulur.",
            f"OLLAMA_CONTEXT_LENGTH={esik} ayarlayın (Windows: kurulum betiği sorar) ya da Ollama uygulamasının "
            "ayarlarından Context length'i büyütün; sonra Ollama'yı kapatıp yeniden açın.",
        ))
    else:
        gpu = m.get("gpu_yuzde")
        bulgular.append(Bulgu(
            "tamam" if gpu in (None, 100) else "uyari",
            f"{model} bellekte, bağlam penceresi {m['baglam']} token",
            f"GPU'da %{gpu}" if gpu is not None else "",
            "" if gpu in (None, 100) else "Modelin bir kısmı işlemcide çalışıyor: cevaplar yavaşlar. Diğer modelleri "
            "boşaltın ya da daha küçük bir model seçin.",
        ))
    if len(yuklu) > 1:
        bulgular.append(Bulgu(
            "uyari", f"Bellekte {len(yuklu)} model var", ", ".join(yuklu),
            "Panelde 'Diğer modelleri boşalt' ya da: ollama stop <model>",
        ))
    return bulgular


def demo_kaydi() -> Bulgu:
    from planlayici.llm.kayit import KayitDosyasi, KayitHatasi, kayit_ayari

    kip, yol = kayit_ayari()
    try:
        o = KayitDosyasi.ac(yol).ozet()
    except KayitHatasi as e:
        return Bulgu("hata" if kip == "oynat" else "uyari", "Demo kaydı okunamadı", str(e))
    if not o["guncel"]:
        return Bulgu(
            "uyari", f"Demo kaydı eski istemlerle yapılmış ({', '.join(o['istem_surumleri'])})",
            f"Şimdiki istem sürümü {o['guncel_istem_surumu']}: kayıttan oynatmada bazı akışlar bulunamaz.",
            "Canlı modelle yeniden kaydedin: python -m planlayici.llm.kayit --kaydet --sifirdan",
        )
    return Bulgu(
        "tamam", f"Demo kaydı: {o['kayit_sayisi']} cevap ({', '.join(o['modeller'])})",
        "Panel bu kayıtla çalışıyor (LLM_KAYIT=oynat)." if kip == "oynat"
        else "Ollama'sız bilgisayarda: baslat --kayittan",
    )


def sonuclar(klasor: Path | None = None) -> Bulgu:
    klasor = klasor or KOK / "sonuclar"
    n = len(list(klasor.glob("*.json"))) if klasor.is_dir() else 0
    if not n:
        return Bulgu(
            "bilgi", "Deney sonuçları yok", "Panelin Deney sonuçları sekmesi boş görünür; başka her şey çalışır.",
            "Ekipte paylaşılan sonuclar_yedek_*.zip'i repo köküne açın (kurulum betiği zip'i kendisi bulup açar).",
        )
    return Bulgu("tamam", f"Deney sonuçları: {n} dosya", str(klasor))


def git_bilgisi() -> Bulgu | None:
    try:
        dal, kisa = (
            subprocess.run(["git", "-C", str(KOK), *a], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=10, check=True)
            .stdout.strip()
            for a in (["rev-parse", "--abbrev-ref", "HEAD"], ["rev-parse", "--short", "HEAD"])
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return Bulgu("bilgi", f"Kod: {dal} @ {kisa}")


def denetle(llmsiz: bool = False, model_yukle: bool = False, sonuc_klasoru: Path | None = None) -> list[Bulgu]:
    bulgular = [python_surumu(), paketler()]
    bulgular.append(yol_uzunlugu())
    if bulgular[1].durum != "tamam":
        return [b for b in bulgular if b]  # paketler yoksa gerisi denetlenemez
    bulgular.append(cozucu())
    ayar, a = ayarlar()
    bulgular.append(ayar)
    if a is not None and not llmsiz:
        bulgular.extend(llm(a, model_yukle))
    bulgular += [demo_kaydi(), sonuclar(sonuc_klasoru), git_bilgisi()]
    return [b for b in bulgular if b]


ETIKET = {"tamam": "TAMAM", "uyari": "UYARI", "hata": "HATA ", "bilgi": "BİLGİ"}


def yazdir(bulgular: list[Bulgu]) -> int:
    """Bulguları yazar; hata sayısını döndürür."""
    for b in bulgular:
        print(f"[{ETIKET[b.durum]}] {b.baslik}")
        if b.ayrinti:
            print(f"        {b.ayrinti}")
        if b.cozum:
            print(f"        → {b.cozum}")
    hata = sum(b.durum == "hata" for b in bulgular)
    uyari = sum(b.durum == "uyari" for b in bulgular)
    print(f"\nSonuç: {hata} hata, {uyari} uyarı." + (" Kurulum hazır." if not hata else ""))
    return hata


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="python -m planlayici.kontrol", description=__doc__.splitlines()[0])
    ap.add_argument("--llmsiz", action="store_true", help="yerel LLM denetimlerini atla")
    ap.add_argument("--model-yukle", action="store_true", help="model bellekte değilse yükle, bağlam penceresini ölç")
    args = ap.parse_args(argv)
    print(f"Kurulum denetimi · {KOK}\n")
    return 1 if yazdir(denetle(args.llmsiz, args.model_yukle)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
