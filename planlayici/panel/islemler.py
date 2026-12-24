"""Panelin işlemleri: bölüm verisi, çözüm, LLM'li planlama işleri ve deney sonuçlarının özeti.

HTTP'den bağımsızdır; `sunucu.py` bu fonksiyonları JSON uç noktalarına bağlar. Bütün hesap bu
bilgisayarda yapılır: program OR-Tools CP-SAT ile, LLM çağrıları yerel sunucuyla (Ollama).
"""

from __future__ import annotations

import json
import os
import statistics
import threading
import time
import urllib.request
import uuid
from collections import Counter
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from planlayici.alan import GUNLER, SAATLER, Bolum, Program
from planlayici.cozucu import CozumSonucu, coz
from planlayici.cozucu_onerileri import cozucu_onerileri
from planlayici.degerlendirme.degisim import program_degisimi
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.degerlendirme.kalite import program_kalitesi
from planlayici.demo import KOK, kosul_aciklamasi
from planlayici.kosullar import KOSUL_TIPLERI, Kosul, kanonik, kosullari_ayristir, referans_hatalari
from planlayici.llm.istemci import yerel_adres, yerel_agda_mi
from planlayici.llm.kayit import (
    KIPLER,
    KaydedenIstemci,
    KayitDosyasi,
    KayitHatasi,
    kayit_ayari,
    oynatan_kur,
)
from planlayici.panel.izleme import IptalEdildi, IzleyenIstemci

BOLUMLER = {
    1: {
        "veri": KOK / "veriler" / "ornek_bolum.json",
        "senaryolar": KOK / "deneyler" / "senaryolar.json",
        "kisa_ad": "Bilgisayar Mühendisliği",
    },
    2: {
        "veri": KOK / "veriler" / "ikinci_bolum.json",
        "senaryolar": KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json",
        "kisa_ad": "Elektrik-Elektronik Mühendisliği",
    },
}

# Demo ve sunum için önerilen model (Faz 4'ün en doğrusu); yoksa .env'deki ya da ilk model seçilir
ONERILEN_MODEL = "gemma4:12b"

# Bağlam penceresi bundan kısaysa Ollama uzun istemi hata vermeden kırpar (docs/YEREL_LLM.md)
ONERILEN_BAGLAM = 8192

# Planla sekmesindeki örnek istekler; arayüz bunları /api/durum'dan alır. Kayıttan oynatma da
# bunları kaydeder (planlayici/llm/kayit.py): değişirse demo kaydı yenilenmeli.
ORNEK_ISTEKLER = {
    1: (
        "Ahmet Hoca cuma günleri gelemiyor",
        "2. sınıfların dersleri mümkünse sabah olsun",
        "Algoritma Analizi ikişer saat blok halinde işlensin",
    ),
    2: (),
}


class PanelHatasi(ValueError):
    """İsteğin kendisinden kaynaklanan, kullanıcıya gösterilecek hata (HTTP 400)."""


class Mesgul(RuntimeError):
    """Başka bir LLM işi sürerken yenisi başlatılamaz (HTTP 409)."""


# --- Bölüm verisi ve senaryolar ----------------------------------------------------------------


@lru_cache(maxsize=None)
def bolum_yukle(no: int) -> Bolum:
    if no not in BOLUMLER:
        raise PanelHatasi(f"Bilinmeyen bölüm: {no}")
    return Bolum.yukle(BOLUMLER[no]["veri"])


def bolum_sozlugu(no: int) -> dict:
    """Bölümün arayüzde gösterilecek verisi; hoca ve sınıf başına haftalık ders saati dahil."""
    b = bolum_yukle(no)
    return {
        "no": no,
        "ad": b.ad,
        "kisa_ad": BOLUMLER[no]["kisa_ad"],
        "gunler": list(GUNLER),
        "saatler": list(SAATLER),
        "toplam_saat": sum(d.haftalik_saat for d in b.dersler),
        "hocalar": [
            {
                "id": h.id,
                "ad": h.ad,
                "saat": sum(d.haftalik_saat for d in b.hoca_dersleri(h.id)),
                "dersler": [d.id for d in b.hoca_dersleri(h.id)],
            }
            for h in b.hocalar
        ],
        "derslikler": [r.model_dump() for r in b.derslikler],
        "gruplar": [
            {**g.model_dump(), "saat": sum(d.haftalik_saat for d in b.grup_dersleri(g.id))}
            for g in b.gruplar
        ],
        "dersler": [
            {**d.model_dump(), "uygun_derslikler": [r.id for r in b.uygun_derslikler(d)]}
            for d in b.dersler
        ],
    }


@lru_cache(maxsize=None)
def _senaryolar() -> tuple[dict, ...]:
    liste = []
    for no, ayar in BOLUMLER.items():
        for s in json.loads(ayar["senaryolar"].read_text(encoding="utf-8")):
            liste.append(
                {
                    "id": s["id"],
                    "bolum": no,
                    "aciklama": s.get("aciklama", ""),
                    "istekler": s["istekler"],
                    "beklenen_kosullar": s["beklenen_kosullar"],
                    "cozulebilir": s.get("cozulebilir"),
                    "beklenen_celiski": s.get("beklenen_celiski") or [],
                }
            )
    return tuple(liste)


def senaryolar() -> list[dict]:
    """İki bölümün senaryo setleri (S1–S8, ES1–ES6): istekler ve altın koşullar."""
    return [dict(s) for s in _senaryolar()]


# --- Koşullar ---------------------------------------------------------------------------------


def _ilgili_dersler(kosul, bolum: Bolum) -> list[str]:
    """Koşulun etkilediği dersler (arayüz bunları programda vurgular)."""
    hedef_turu = getattr(kosul, "hedef_turu", None)
    if hedef_turu == "hoca":
        return [d.id for d in bolum.hoca_dersleri(kosul.hedef_id)]
    if hedef_turu == "grup":
        return [d.id for d in bolum.grup_dersleri(kosul.hedef_id)]
    if hedef_turu == "ders":
        return [kosul.hedef_id]
    if hasattr(kosul, "ders_idler"):
        return list(kosul.ders_idler)
    if hasattr(kosul, "ders_id"):
        return [kosul.ders_id]
    return []


def _aciklama(kosul, bolum: Bolum) -> str:
    """Koşulun Türkçe açıklaması; bölümde olmayan bir kimlik geçiyorsa koşulun tipi ve nedeni."""
    hatalar = referans_hatalari(kosul, bolum)
    return f"{kosul.tip}: {', '.join(hatalar)}" if hatalar else kosul_aciklamasi(kosul, bolum)


def kosul_sozlugu(kosul, bolum: Bolum) -> dict:
    return {
        "kosul": kosul.model_dump(),
        "aciklama": kosul_aciklamasi(kosul, bolum),
        "ilgili_dersler": _ilgili_dersler(kosul, bolum),
    }


def _dogrulama_mesaji(e: ValidationError) -> str:
    parcalar = []
    for h in e.errors()[:4]:
        alan = ".".join(str(x) for x in h["loc"][3:])  # ("kosullar", sıra, tip, alan...)
        mesaj = str(h["msg"]).removeprefix("Value error, ")
        parcalar.append(f"{alan}: {mesaj}" if alan else mesaj)
    return "Koşul geçersiz: " + "; ".join(parcalar)


def kosullari_oku(liste) -> list[Kosul]:
    """Arayüzden gelen koşul sözlüklerini doğrular. Şemada olmayan alanlar atılır."""
    if not isinstance(liste, list):
        raise PanelHatasi("'kosullar' bir liste olmalı")
    temiz = []
    for i, k in enumerate(liste):
        tip = k.get("tip") if isinstance(k, dict) else None
        if tip not in KOSUL_TIPLERI:
            raise PanelHatasi(f"Koşul geçersiz: #{i}: bilinmeyen koşul tipi: {tip!r}")
        alanlar = KOSUL_TIPLERI[tip].model_fields
        temiz.append({a: v for a, v in k.items() if a in alanlar})
    try:
        return kosullari_ayristir(temiz)
    except ValidationError as e:
        raise PanelHatasi(_dogrulama_mesaji(e)) from e


def _referanslari_denetle(kosullar: list[Kosul], bolum: Bolum) -> None:
    hatalar = [(i, referans_hatalari(k, bolum)) for i, k in enumerate(kosullar)]
    hatalar = [(i, h) for i, h in hatalar if h]
    if hatalar:
        raise PanelHatasi("; ".join(f"#{i}: {', '.join(h)}" for i, h in hatalar))


def kosul_dogrula(bolum_no: int, kosul: dict) -> dict:
    """Elle eklenen tek koşulu doğrular; okunur açıklamasıyla döndürür."""
    bolum = bolum_yukle(bolum_no)
    [k] = kosullari_oku([kosul])
    _referanslari_denetle([k], bolum)
    return kosul_sozlugu(k, bolum)


# --- Çözüm ------------------------------------------------------------------------------------


def cozum_sozlugu(bolum: Bolum, kosullar: list[Kosul], cozum: CozumSonucu) -> dict:
    d = {
        "durum": cozum.durum,
        "sure_sn": round(cozum.sure_sn, 2),
        "kalite_sure_sn": round(cozum.kalite_sure_sn, 2),
        "ceza": cozum.ceza,
        "saglanmayan_tercihler": cozum.saglanmayan_tercihler,
        "celisen_kosullar": cozum.celisen_kosullar,
        "temel_kurallar_cozumsuz": cozum.temel_kurallar_cozumsuz,
        "kalite_cezasi": cozum.kalite_cezasi,
        "atamalar": None,
        "kosul_sonuclari": None,
        "temel_ihlaller": [],
        "gecerli": None,
        "kalite": None,
    }
    if cozum.program is not None:
        rapor = denetle(bolum, cozum.program, kosullar)
        d.update(
            atamalar=[a.model_dump() for a in cozum.program.atamalar],
            kosul_sonuclari=rapor.kosul_sonuclari,
            temel_ihlaller=rapor.temel_ihlaller,
            gecerli=rapor.gecerli,
            kalite=program_kalitesi(bolum, cozum.program),
        )
    return d


def _metinli(kosullar: list[Kosul], bolum: Bolum) -> list[Kosul]:
    """Kaynak metni boş koşullara (altın ya da elle eklenen) Türkçe açıklamasını koyar."""
    return [
        k if k.kaynak_metin else k.model_copy(update={"kaynak_metin": kosul_aciklamasi(k, bolum)})
        for k in kosullar
    ]


def yedek_uzlasma(bolum: Bolum, kosullar: list[Kosul], cozum: CozumSonucu) -> dict:
    """LLM'siz, kural tabanlı açıklama (uzlaştırıcının yedeği)."""
    from planlayici.ajanlar.uzlastirici import Uzlastirici

    celisenler = _metinli([kosullar[i] for i in cozum.celisen_kosullar], bolum)
    u = Uzlastirici._yedek(celisenler, cozum.temel_kurallar_cozumsuz)
    return {"aciklama": u.aciklama, "oneriler": u.oneriler, "kaynak": "kural", "degisiklikler": []}


def degisiklik_sozlugu(d, kosullar: list[Kosul], bolum: Bolum) -> dict:
    """Bir uzlaşma önerisi arayüz için: yeni koşul okunur açıklamasıyla, kaynak metni korunarak."""
    s = d.sozluk()
    if d.yeni_kosul is not None and d.kosul is not None:
        yeni = d.yeni_kosul.model_copy(update={"kaynak_metin": kosullar[d.kosul].kaynak_metin})
        s["yeni_kosul"] = kosul_sozlugu(yeni, bolum)
    return s


def programi_oku(atamalar, bolum: Bolum) -> Program | None:
    """Arayüzün elindeki program (atama listesi). Boşsa None; bölüme ait değilse PanelHatasi."""
    if not atamalar:
        return None
    try:
        program = Program.model_validate({"atamalar": atamalar})
    except ValidationError as e:
        raise PanelHatasi(f"Önceki program okunamadı: {e.errors()[0]['msg']}") from e
    dersler, derslikler = {d.id for d in bolum.dersler}, {r.id for r in bolum.derslikler}
    for a in program.atamalar:
        if a.ders_id not in dersler or a.derslik_id not in derslikler:
            raise PanelHatasi(f"Önceki program bu bölümün değil: {a.ders_id}, {a.derslik_id}")
    return program


def coz_yukle(
    bolum_no: int,
    kosul_listesi,
    kalite: bool = True,
    zaman_siniri_sn: float = 30.0,
    onceki=None,
    koru: bool = True,
) -> dict:
    """Koşullarla LLM'siz çözer. Çözüm yoksa çelişen küme ve kural tabanlı açıklama döner.

    `onceki` eldeki programın atamalarıdır: `koru` ise ondan en az uzaklaşan program aranır (bkz. coz),
    değilse program baştan kurulur. İki durumda da `degisim` ona göre nelerin yer değiştirdiğini söyler.
    """
    bolum = bolum_yukle(bolum_no)
    kosullar = kosullari_oku(kosul_listesi)
    _referanslari_denetle(kosullar, bolum)
    onceki = programi_oku(onceki, bolum)
    cozum = coz(
        bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn, kalite=kalite, zorunlu_ipucu=True,
        onceki=onceki if koru else None,
    )
    sonuc = {
        "cozum": cozum_sozlugu(bolum, kosullar, cozum),
        "kosullar": [kosul_sozlugu(k, bolum) for k in kosullar],
        "uzlasma": None,
        "degisim": None,
    }
    if cozum.durum == "cozumsuz":
        sonuc["uzlasma"] = yedek_uzlasma(bolum, kosullar, cozum)
    if onceki is not None and cozum.program is not None:
        degisim = program_degisimi(bolum, onceki, cozum.program)
        sonuc["degisim"] = degisim | {"korundu": koru, "kanitli": cozum.degisim_kanitli}
    return sonuc


def gevset_yukle(bolum_no: int, kosul_listesi, celisen) -> dict:
    """Çelişen her koşul için çözücünün bulduğu en küçük gevşetme (LLM'siz).

    `celisen`: aynı koşullarla `coz_yukle` sonucundaki `celisen_kosullar`.
    """
    bolum = bolum_yukle(bolum_no)
    kosullar = kosullari_oku(kosul_listesi)
    _referanslari_denetle(kosullar, bolum)
    if not isinstance(celisen, list) or not all(
        type(i) is int and 0 <= i < len(kosullar) and kosullar[i].zorunlu for i in celisen
    ):
        raise PanelHatasi("'celisen' zorunlu koşulların sıra numaraları olmalı")
    oneriler = []
    for o in cozucu_onerileri(bolum, kosullar, celisen):
        s = o.sozluk()
        if o.yeni_kosul is not None:
            s["yeni_kosul"] = kosul_sozlugu(o.yeni_kosul, bolum)
        oneriler.append(s)
    return {"oneriler": oneriler}


def _cozum_ozeti(cozum: CozumSonucu) -> str:
    if cozum.durum == "cozuldu":
        ek = f" (kalite cezası {cozum.kalite_cezasi})" if cozum.kalite_cezasi is not None else ""
        return f"Program bulundu{ek}"
    if cozum.durum == "cozumsuz":
        if cozum.temel_kurallar_cozumsuz:
            return "Koşullar olmadan da çözüm yok"
        return "Çözüm yok; çelişen koşullar: " + ", ".join(f"#{i}" for i in cozum.celisen_kosullar)
    return f"Süre sınırında çözüm bulunamadı ({cozum.sure_sn:.0f} sn)"


# --- Yerel LLM --------------------------------------------------------------------------------


def _dotenv() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(KOK / ".env")  # ortam değişkenleri .env'i ezer
    except ImportError:
        pass


def llm_ayarlari() -> dict:
    """.env / ortam değişkenlerinden LLM ayarları. Düşünme belirtilmemişse kapalı ("none")."""
    _dotenv()
    e = os.environ.get
    return {
        "saglayici": e("LLM_SAGLAYICI", "mock").strip().lower(),
        "base_url": e("LLM_BASE_URL", "http://localhost:11434/v1").strip().rstrip("/"),
        "api_key": e("LLM_API_KEY", "ollama"),
        "model": e("LLM_MODEL", "").strip(),
        "sicaklik": float(e("LLM_SICAKLIK", "0") or 0),
        "zaman_asimi": float(e("LLM_ZAMAN_ASIMI_SN", "300") or 300),
        "json_modu": e("LLM_JSON_MODU", "sema").strip().lower() or "sema",
        "dusunme": e("LLM_DUSUNME", "").strip().lower() or "none",
        # Kayıttan oynatma / kaydetme (planlayici/llm/kayit.py); yalnızca panel kullanır
        "kayit": kayit_ayari()[0],
        "kayit_dosyasi": kayit_ayari()[1],
    }


# Yerel sunucuya vekil sunucu (proxy) üzerinden gidilmez (bkz. yerel_agda_mi)
_dogrudan = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_json(url: str, veri: dict | None = None, zaman_asimi: float = 2.0, api_key: str | None = None):
    url = yerel_adres(url)
    basliklar = {"Content-Type": "application/json"}
    if api_key:
        basliklar["Authorization"] = f"Bearer {api_key}"
    govde = None if veri is None else json.dumps(veri).encode("utf-8")
    istek = urllib.request.Request(url, data=govde, headers=basliklar)
    ac = _dogrudan.open if yerel_agda_mi(url) else urllib.request.urlopen
    with ac(istek, timeout=zaman_asimi) as yanit:
        return json.loads(yanit.read().decode("utf-8"))


def _ollama_kok(base_url: str) -> str | None:
    """OpenAI uyumlu adresten Ollama'nın kendi API'sinin kökü (yüklü modeller için)."""
    return base_url[: -len("/v1")] if base_url.endswith("/v1") else None


def llm_durumu() -> dict:
    """LLM sunucusu açık mı, hangi modeller var, hangileri belleğe yüklü (bağlam penceresiyle)?

    Kayıttan oynatmada sunucuya hiç gidilmez: modeller kayıttakilerdir, `kayit` kaydın özetidir.
    """
    a = llm_ayarlari()
    d = {
        "base_url": a["base_url"],
        "env_model": a["model"],
        "dusunme": a["dusunme"],
        "ulasilabilir": False,
        "modeller": [],
        "yuklu": [],
        "onerilen_model": None,
        "onerilen_baglam": ONERILEN_BAGLAM,
        "kayit": None,
        "hata": None,
    }
    if a["kayit"] not in KIPLER:
        d["hata"] = f"Bilinmeyen LLM_KAYIT değeri: '{a['kayit']}'. Boş, 'oynat' ya da 'kaydet' olmalı (.env)."
        return d
    if a["kayit"]:
        try:
            k = KayitDosyasi.ac(a["kayit_dosyasi"], olustur=a["kayit"] == "kaydet")
        except KayitHatasi as e:
            d["hata"] = str(e)
            return d
        d["kayit"] = {"kip": a["kayit"], **k.ozet()}
        if a["kayit"] == "oynat":
            d["modeller"] = k.modeller
            d["ulasilabilir"] = bool(k.modeller)
            d["onerilen_model"] = a["model"] if a["model"] in k.modeller else (k.modeller or [None])[0]
            if not k.modeller:
                d["hata"] = f"Kayıt dosyası boş: {k.yol}"
            return d
    try:
        cevap = _http_json(a["base_url"] + "/models", api_key=a["api_key"])
        d["modeller"] = sorted(m["id"] for m in cevap.get("data", []) if m.get("id"))
        d["ulasilabilir"] = True
    except (OSError, ValueError, KeyError, TypeError) as e:
        d["hata"] = (
            f"LLM sunucusuna ulaşılamadı ({a['base_url']}). Ollama açık mı? LLM'siz kipler yine "
            f"çalışır. Ayrıntı: {e}"
        )
        return d
    kok = _ollama_kok(a["base_url"])
    if kok:
        try:
            ps = _http_json(kok + "/api/ps")
            for m in ps.get("models", []):
                boyut = m.get("size") or 0
                d["yuklu"].append(
                    {
                        "ad": m.get("name") or m.get("model"),
                        "gpu_yuzde": round(100 * (m.get("size_vram") or 0) / boyut) if boyut else None,
                        # Ollama'nın bu model için açtığı bağlam penceresi (token); eski sürümler bildirmez
                        "baglam": m.get("context_length"),
                    }
                )
        except (OSError, ValueError, KeyError, TypeError):
            pass
    for aday in (a["model"], ONERILEN_MODEL):
        if aday and aday in d["modeller"]:
            d["onerilen_model"] = aday
            break
    else:
        d["onerilen_model"] = d["modeller"][0] if d["modeller"] else None
    return d


def canli_istemci(model: str | None):
    """Seçilen modelle OpenAI uyumlu istemci; diğer ayarlar .env'den."""
    from planlayici.llm.istemci import OpenAIUyumluIstemci

    a = llm_ayarlari()
    model = (model or a["model"] or "").strip()
    if not model:
        raise PanelHatasi("Model seçilmedi.")
    return OpenAIUyumluIstemci(
        base_url=yerel_adres(a["base_url"]),
        api_key=a["api_key"],
        model=model,
        sicaklik=a["sicaklik"],
        zaman_asimi=a["zaman_asimi"],
        json_modu=a["json_modu"],
        dusunme=a["dusunme"],
    )


def istemci_kur(model: str | None):
    """Panel işlerinin istemcisi. (Testler bunu değiştirir.)

    LLM_KAYIT=oynat ise LLM çağrılmaz, kayıttaki cevaplar döner; LLM_KAYIT=kaydet ise canlı
    cevaplar kayda da yazılır (planlayici/llm/kayit.py).
    """
    a = llm_ayarlari()
    if a["kayit"] not in KIPLER:
        raise PanelHatasi(f"Bilinmeyen LLM_KAYIT değeri: '{a['kayit']}'. Boş, 'oynat' ya da 'kaydet' olmalı.")
    try:
        if a["kayit"] == "oynat":
            return oynatan_kur(model, a["kayit_dosyasi"])
        if a["kayit"] == "kaydet":
            return KaydedenIstemci(canli_istemci(model), KayitDosyasi.ac(a["kayit_dosyasi"], olustur=True))
    except KayitHatasi as e:
        raise PanelHatasi(str(e)) from e
    return canli_istemci(model)


def model_bosalt(model: str) -> dict:
    """Modeli Ollama'nın belleğinden çıkarır (iki model yüklüyken demo 3–4 kat yavaşlıyor)."""
    a = llm_ayarlari()
    if a["kayit"] == "oynat":
        raise PanelHatasi("Kayıttan oynatmada model belleğe yüklenmez; boşaltılacak bir şey yok.")
    kok = _ollama_kok(a["base_url"])
    if not kok:
        raise PanelHatasi("Model boşaltma yalnızca Ollama ile çalışır.")
    if not model:
        raise PanelHatasi("Model adı boş.")
    try:
        _http_json(kok + "/api/generate", {"model": model, "keep_alive": 0, "stream": False}, zaman_asimi=60)
    except OSError as e:
        raise PanelHatasi(f"{model} bellekten çıkarılamadı: {e}") from e
    return {"bosaltilan": model}


def _model_adi(istemci) -> str:
    return getattr(istemci, "model", None) or "LLM"


# --- Arka plan işleri (LLM çağrıları uzun sürer) --------------------------------------------------


class Is:
    """Bir arka plan işi: adımları ve LLM çağrıları. Arayüz `sozluk()`'ü iş sürerken sorar.

    Çağrıların tam metni (istem, cevap, şema) büyük olduğu için `sozluk()`'e girmez; tek tek
    `cagri_ayrintisi()` ile alınır.
    """

    def __init__(self, tur: str, girdi: dict | None = None):
        self.id = uuid.uuid4().hex[:12]
        self.tur = tur
        self.girdi = girdi or {}  # işi başlatan istek; sayfa yenilenince arayüz süren işe bununla döner
        self.durum = "calisiyor"  # calisiyor | bitti | hata | durduruldu
        self.adimlar: list[dict] = []
        self.cagrilar: list[dict] = []
        self.sonuc: dict | None = None
        self.hata: str | None = None
        self.baslangic = time.monotonic()
        self.bitis: float | None = None
        self._kilit = threading.Lock()
        self._durdur = threading.Event()

    def _gecen(self) -> float:
        return time.monotonic() - self.baslangic

    # --- adımlar ---

    def adim(self, ad: str, ayrinti: str = "", alt: bool = False, tur: str = "") -> dict:
        a = {
            "ad": ad, "ayrinti": ayrinti, "durum": "calisiyor", "sure_sn": None, "alt": alt, "tur": tur,
            "bas_sn": round(self._gecen(), 2), "_t": time.monotonic(),
        }
        with self._kilit:
            self.adimlar.append(a)
        return a

    def bitir(self, a: dict, ayrinti: str | None = None, durum: str = "bitti", **ek) -> None:
        with self._kilit:
            a["durum"] = durum
            a["sure_sn"] = round(time.monotonic() - a["_t"], 1)
            if ayrinti is not None:
                a["ayrinti"] = ayrinti
            a.update(ek)

    # --- LLM çağrıları (planlayici/panel/izleme.py yazar) ---

    def cagri_basla(
        self, ajan: str, mesajlar: list[dict], sema: dict | None, istek_no: int | None = None, deneme: int = 1
    ) -> dict:
        c = {
            "ajan": ajan, "istek_no": istek_no, "deneme": deneme, "durum": "calisiyor",
            "bas_sn": round(self._gecen(), 2), "sure_sn": None, "ozet": "", "dikkat": False,
            "_t": time.monotonic(), "_mesajlar": [dict(m) for m in mesajlar], "_sema": sema, "_cevap": None,
        }
        with self._kilit:
            c["no"] = len(self.cagrilar) + 1
            self.cagrilar.append(c)
        return c

    def cagri_bitir(self, c: dict, cevap: str | None = None, hata: str | None = None, **ek) -> None:
        with self._kilit:
            c["durum"] = "bitti" if hata is None else "hata"
            c["sure_sn"] = round(time.monotonic() - c["_t"], 2)
            c["_cevap"] = cevap
            if hata is not None:
                c.update(ozet=hata, dikkat=True)
            c.update(ek)

    def cagri_ayrintisi(self, no: int) -> dict | None:
        """Çağrının tamamı: gönderilen mesajlar, istenen JSON şeması ve modelin ham cevabı."""
        with self._kilit:
            c = next((c for c in self.cagrilar if c["no"] == no), None)
            if c is None:
                return None
            return _acik(c) | {"mesajlar": c["_mesajlar"], "sema": c["_sema"], "cevap": c["_cevap"]}

    # --- durdurma ---

    def durdur(self) -> None:
        """İşi durdurmayı ister. Süren LLM çağrısı yarıda kesilmez; o bitince iş bırakılır."""
        self._durdur.set()

    def durdurulduysa_birak(self) -> None:
        if self._durdur.is_set():
            raise IptalEdildi

    def bekle(self, sn: float) -> None:
        """Durdurma isteğine hemen cevap veren bekleme."""
        if self._durdur.wait(sn):
            raise IptalEdildi

    # --- arayüze ---

    def sozluk(self) -> dict:
        simdi = time.monotonic()
        with self._kilit:
            return {
                "id": self.id,
                "tur": self.tur,
                "girdi": self.girdi,
                "durum": self.durum,
                "durduruluyor": self.durum == "calisiyor" and self._durdur.is_set(),
                "adimlar": [_acik(a, simdi) for a in self.adimlar],
                "cagrilar": [_acik(c, simdi) for c in self.cagrilar],
                "sonuc": self.sonuc if self.durum == "bitti" else None,
                "hata": self.hata,
                "gecen_sn": round((self.bitis or simdi) - self.baslangic, 1),
            }

    def kapat(self, durum: str, sonuc: dict | None = None, hata: str | None = None) -> None:
        with self._kilit:
            if durum != "bitti":
                for a in [*self.adimlar, *self.cagrilar]:
                    if a["durum"] == "calisiyor":
                        a["durum"] = durum
                        a["sure_sn"] = round(time.monotonic() - a["_t"], 1)
            self.sonuc, self.hata = sonuc, hata
            self.bitis = time.monotonic()
            self.durum = durum


def _acik(kayit: dict, simdi: float | None = None) -> dict:
    """Adımın ya da çağrının arayüze giden alanları ("_" ile başlayanlar içeride kalır)."""
    d = {k: v for k, v in kayit.items() if not k.startswith("_")}
    if simdi is not None and kayit["durum"] == "calisiyor":
        d["gecen_sn"] = round(simdi - kayit["_t"], 1)
    return d


def hata_metni(e: BaseException) -> str:
    from planlayici.llm.istemci import LLMBaglantiHatasi

    if isinstance(e, (PanelHatasi, LLMBaglantiHatasi)):
        return str(e)
    return f"{type(e).__name__}: {e}"


class IsYoneticisi:
    """Aynı anda tek LLM işi çalışır; yerel model ikinci işi ancak sırayla yapabilir."""

    EN_COK_IS = 30

    def __init__(self) -> None:
        self._isler: dict[str, Is] = {}
        self._kilit = threading.Lock()
        self._llm = threading.Lock()
        self._suren: Is | None = None

    def baslat(self, tur: str, hedef: Callable[[Is], dict], girdi: dict | None = None) -> Is:
        if not self._llm.acquire(blocking=False):
            raise Mesgul("Başka bir LLM işi sürüyor; bitmesini bekleyin ya da durdurun.")
        is_ = Is(tur, girdi)
        self._suren = is_
        with self._kilit:
            self._isler[is_.id] = is_
            bitenler = [i for i in self._isler.values() if i.durum != "calisiyor"]
            for eski in bitenler[: max(0, len(self._isler) - self.EN_COK_IS)]:
                del self._isler[eski.id]

        def calis() -> None:
            durum, sonuc, hata = "hata", None, None
            try:
                sonuc = hedef(is_)
                durum = "bitti"
            except IptalEdildi:
                durum = "durduruldu"
            except Exception as e:  # işin hatası arayüzde gösterilir
                hata = hata_metni(e)
            finally:
                # Önce kilit: arayüz işin bittiğini görünce hemen yenisini başlatabilsin
                self._suren = None
                self._llm.release()
                is_.kapat(durum, sonuc, hata)

        threading.Thread(target=calis, name=f"panel-{tur}", daemon=True).start()
        return is_

    def getir(self, is_id: str) -> Is | None:
        with self._kilit:
            return self._isler.get(is_id)

    def calisiyor_mu(self) -> bool:
        return self._llm.locked()

    def suren(self) -> Is | None:
        """Şu an süren LLM işi (sayfa yenilenince arayüz ona döner)."""
        return self._suren


def kiyas_sozlugu(bolum: Bolum, kosullar: list[Kosul], kiyas) -> dict:
    """Sadece LLM'in programı ve denetimi (kıyas yöntemi)."""
    d = {
        "cozum_yok_dedi": kiyas.cozum_yok_dedi,
        "aciklama": kiyas.aciklama,
        "hata": kiyas.hata,
        "atamalar": None,
        "atama_sayisi": 0,
        "gereken_saat": sum(x.haftalik_saat for x in bolum.dersler),
        "temel_ihlaller": [],
        "kosul_sonuclari": None,
        "gecerli": False,
    }
    if kiyas.program is not None:
        r = denetle(bolum, kiyas.program, kosullar)
        d.update(
            atamalar=[a.model_dump() for a in kiyas.program.atamalar],
            atama_sayisi=len(kiyas.program.atamalar),
            temel_ihlaller=r.temel_ihlaller,
            kosul_sonuclari=r.kosul_sonuclari,
            gecerli=r.gecerli,
        )
    return d


def _kiyas_ozeti(k: dict) -> str:
    if k["atamalar"] is None:
        return "“Çözüm yok” dedi" if k["cozum_yok_dedi"] else f"Program vermedi: {k['hata'] or ''}"
    return (
        f"{k['atama_sayisi']} atama ({k['gereken_saat']} gerekiyordu), "
        f"{len(k['temel_ihlaller'])} temel kural ihlali"
    )


def altinla_esle(kosullar: list[Kosul], altin: list[Kosul]) -> tuple[list[bool], list[Kosul]]:
    """Hangi koşullar altın etikette de var, altından hangileri eksik? (kosullar.kanonik ile)"""
    kalan = Counter(kanonik(k) for k in altin)
    eslesen = []
    for k in kosullar:
        a = kanonik(k)
        eslesen.append(kalan[a] > 0)
        kalan[a] -= kalan[a] > 0
    eksik = []
    for k in altin:
        a = kanonik(k)
        if kalan[a] > 0:
            kalan[a] -= 1
            eksik.append(k)
    return eslesen, eksik


def altin_kiyasi(bolum_no: int, istekler: list[str], kosullar: list[Kosul]) -> dict | None:
    """İstekler bir senaryonunkilerle birebir aynıysa LLM'in koşulları altın etiketle karşılaştırılır.

    Eşleme deneylerdeki gibidir (kosullar.kanonik; bkz. degerlendirme/metrikler.py): `eslesen`,
    koşullarla aynı sırada, hangilerinin altın etikette de olduğunu; `eksik`, LLM'in çıkarmadığı
    altın koşulları söyler. Başka istekler için etiket yoktur, None döner.
    """
    s = next((s for s in _senaryolar() if s["bolum"] == bolum_no and s["istekler"] == istekler), None)
    if s is None:
        return None
    bolum = bolum_yukle(bolum_no)
    altin = kosullari_ayristir(s["beklenen_kosullar"])
    eslesen, eksik = altinla_esle(kosullar, altin)
    return {
        "senaryo": s["id"],
        "cozulebilir": s["cozulebilir"],
        "altin_sayisi": len(altin),
        "tam_eslesme": all(eslesen) and not eksik,
        "eslesen": eslesen,
        "eksik": [
            kosul_aciklamasi(k, bolum) + ("" if k.zorunlu else f" (tercih, ağırlık {k.agirlik})") for k in eksik
        ],
    }


def _uzlastir(is_: Is, istemci, bolum: Bolum, kosullar: list[Kosul], cozum: CozumSonucu) -> dict:
    from planlayici.ajanlar.uzlastirici import Uzlastirici
    from planlayici.oneri_denetimi import denetim_ozeti, onerileri_denetle

    istemci.istek_no = None
    adim = is_.adim("Uzlaştırıcı", "LLM çelişkiyi açıklıyor ve uzlaşma öneriyor", tur="uzlastirici")
    metinli = _metinli(kosullar, bolum)
    u = Uzlastirici(istemci, bolum).oner(metinli, cozum.celisen_kosullar, cozum.temel_kurallar_cozumsuz)
    yedek = Uzlastirici._yedek(
        [metinli[i] for i in cozum.celisen_kosullar], cozum.temel_kurallar_cozumsuz
    )
    kaynak = "kural" if (u.aciklama, u.oneriler) == (yedek.aciklama, yedek.oneriler) else "llm"
    is_.bitir(
        adim,
        f"{len(u.oneriler)} öneri" + (" (LLM cevap vermedi; kural tabanlı yedek)" if kaynak == "kural" else ""),
        "bitti" if kaynak == "llm" else "uyari",
    )
    sonuc = {"aciklama": u.aciklama, "oneriler": u.oneriler, "kaynak": kaynak, "degisiklikler": []}
    if not u.degisiklikler:
        return sonuc
    is_.durdurulduysa_birak()
    denetim = is_.adim("Öneri denetimi", "Çözücü her öneriyi koşullara uygulayıp yeniden deniyor", tur="denetim")
    onerileri_denetle(bolum, kosullar, u.degisiklikler)
    ozet = denetim_ozeti(u.degisiklikler)
    is_.bitir(
        denetim,
        f"{ozet['toplam']} öneriden {ozet['cozuyor']} tanesi programı kuruyor",
        "bitti" if ozet["cozuyor"] else "uyari",
    )
    sonuc["degisiklikler"] = [degisiklik_sozlugu(d, kosullar, bolum) for d in u.degisiklikler]
    return sonuc


def _kiyasla(is_: Is, istemci, bolum: Bolum, istekler: list[str], kosullar: list[Kosul]) -> dict:
    """Aynı isteklerin programını LLM'e çözücüsüz yazdırır; verilen koşullarla denetler."""
    from planlayici.sadece_llm.uretici import program_uret

    istemci.istek_no = None
    adim = is_.adim(
        "Sadece LLM (kıyas)", f"{_model_adi(istemci)} programı çözücüsüz, tek başına yazıyor", tur="kiyas"
    )
    k = kiyas_sozlugu(bolum, kosullar, program_uret(istemci, bolum, istekler))
    is_.bitir(adim, _kiyas_ozeti(k), "bitti" if k["gecerli"] else "uyari")
    return k


def _yorumla(
    is_: Is, istemci: IzleyenIstemci, bolum: Bolum, istekler: list[str], llm_kontrol: bool
) -> tuple[list[Kosul], dict]:
    """İstekleri ajanlarla koşula çevirir ve adımlarını işe yazar.

    İkinci değer arayüze gider: `kosullar` (hangi istekten geldikleriyle), `uyarilar`, `istek_bilgileri`.
    """
    from planlayici.boru_hatti import isteklerden_kosullar

    yorum_adimi = is_.adim(
        "Yorumlama",
        f"{len(istekler)} istek {_model_adi(istemci)} ile koşula çevriliyor"
        + (" (öz-kontrol açık)" if llm_kontrol else ""),
        tur="yorumlama",
    )
    istek_adimlari: dict[int, dict] = {}
    istek_bilgileri: list[dict] = []
    kaynak_sira: list[int] = []

    def ilerleme(sira: int, istek: str, yorum) -> None:
        if yorum is None:
            is_.durdurulduysa_birak()
            istemci.istek_no = sira
            istek_adimlari[sira] = is_.adim(f"İstek {sira + 1}/{len(istekler)}", istek, alt=True, tur="istek")
            istek_adimlari[sira]["_cagri"] = istemci.cagri_sayisi
            return
        adim = istek_adimlari[sira]
        cagri = istemci.cagri_sayisi - adim["_cagri"]
        ozet = f"{len(yorum.kosullar)} koşul · {yorum.deneme_sayisi} deneme · {cagri} LLM çağrısı"
        if not yorum.gecerli:
            ozet += " · tam doğrulanamadı"
        is_.bitir(
            adim, f"{istek} → {ozet}", "bitti" if yorum.gecerli else "uyari",
            # Arayüz çıkan koşulları istek bitince hemen gösterir; çözücüyü beklemez
            kosullar=[
                {"aciklama": _aciklama(k, bolum), "zorunlu": k.zorunlu, "agirlik": k.agirlik} for k in yorum.kosullar
            ],
            hatalar=list(yorum.hatalar),
        )
        istek_bilgileri.append(
            {
                "istek": istek,
                "kosul_sayisi": len(yorum.kosullar),
                "deneme": yorum.deneme_sayisi,
                "gecerli": yorum.gecerli,
                "hatalar": list(yorum.hatalar),
                "llm_cagrisi": cagri,
                "sure_sn": adim["sure_sn"],
            }
        )
        # Boru hattı bölümde karşılığı olmayan koşulları atar; aynı süzgeçle kaynak isteği izlenir
        kaynak_sira.extend(sira for k in yorum.kosullar if not referans_hatalari(k, bolum))

    kosullar, _yorumlar, uyarilar = isteklerden_kosullar(
        istekler, bolum, istemci, llm_kontrol=llm_kontrol, ilerleme=ilerleme
    )
    is_.bitir(yorum_adimi, f"{len(kosullar)} koşul çıkarıldı" + (f", {len(uyarilar)} uyarı" if uyarilar else ""))
    if len(kaynak_sira) != len(kosullar):  # olmamalı; olursa kaynak gösterilmez
        kaynak_sira = [None] * len(kosullar)
    istemci.istek_no = None
    return kosullar, {
        "kosullar": [kosul_sozlugu(k, bolum) | {"istek_no": s} for k, s in zip(kosullar, kaynak_sira)],
        "uyarilar": uyarilar,
        "istek_bilgileri": istek_bilgileri,
    }


def planla_isi(
    is_: Is,
    bolum_no: int,
    istekler: list[str],
    model: str | None,
    llm_kontrol: bool = True,
    kalite: bool = True,
    kiyas: bool = False,
    istemci=None,
    kayit_hizinda: bool = False,
) -> dict:
    """Zincirin tamamı: istekler → koşullar → program (→ uzlaştırıcı) (→ sadece LLM kıyası).

    `istemci` verilmezse `istemci_kur(model)` (demo kaydı kendi istemcisini verir). `kayit_hizinda`
    yalnızca kayıttan oynatmada etkilidir (bkz. IzleyenIstemci).
    """
    baslangic = time.monotonic()
    bolum = bolum_yukle(bolum_no)
    istemci = IzleyenIstemci(istemci or istemci_kur(model), is_, kayit_hizinda=kayit_hizinda)
    kosullar, yorum = _yorumla(is_, istemci, bolum, istekler, llm_kontrol)

    coz_adimi = is_.adim(
        "Çözücü", "OR-Tools CP-SAT programı kuruyor" + (" (kalite aşaması açık)" if kalite else ""), tur="cozucu"
    )
    cozum = coz(bolum, kosullar, kalite=kalite, zorunlu_ipucu=True)
    is_.bitir(coz_adimi, _cozum_ozeti(cozum), "bitti" if cozum.durum == "cozuldu" else "uyari")

    sonuc = {
        "bolum": bolum_no,
        "istekler": istekler,
        **yorum,
        "altin": altin_kiyasi(bolum_no, istekler, kosullar),
        "cozum": cozum_sozlugu(bolum, kosullar, cozum),
        "uzlasma": None,
        "kiyas": None,
    }
    is_.durdurulduysa_birak()
    if cozum.durum == "cozumsuz":
        sonuc["uzlasma"] = _uzlastir(is_, istemci, bolum, kosullar, cozum)
    if kiyas:
        sonuc["kiyas"] = _kiyasla(is_, istemci, bolum, istekler, kosullar)
    sonuc["llm"] = istemci.bilgi()
    sonuc["kullanim"] = istemci.kullanim()
    sonuc["sure_sn"] = round(time.monotonic() - baslangic, 1)
    return sonuc


def ekle_isi(
    is_: Is,
    bolum_no: int,
    istekler: list[str],
    model: str | None,
    llm_kontrol: bool = True,
    istemci=None,
    kayit_hizinda: bool = False,
) -> dict:
    """Kurulmuş programa sonradan gelen istekler: LLM yalnızca bunları koşula çevirir.

    Eldeki koşullar ve program arayüzdedir; yeni koşulları onlara ekleyip programı `coz_yukle` ile,
    öncekini koruyarak yeniden ister.
    """
    baslangic = time.monotonic()
    bolum = bolum_yukle(bolum_no)
    istemci = IzleyenIstemci(istemci or istemci_kur(model), is_, kayit_hizinda=kayit_hizinda)
    _, yorum = _yorumla(is_, istemci, bolum, istekler, llm_kontrol)
    return {
        "bolum": bolum_no,
        "istekler": istekler,
        **yorum,
        "llm": istemci.bilgi(),
        "kullanim": istemci.kullanim(),
        "sure_sn": round(time.monotonic() - baslangic, 1),
    }


def uzlas_isi(
    is_: Is, bolum_no: int, kosul_listesi, model: str | None, istemci=None, kayit_hizinda: bool = False
) -> dict:
    """Elle değiştirilmiş koşullardaki çelişkiyi LLM'e açıklatır."""
    bolum = bolum_yukle(bolum_no)
    kosullar = kosullari_oku(kosul_listesi)
    _referanslari_denetle(kosullar, bolum)
    adim = is_.adim("Çözücü", "Çelişen koşullar bulunuyor", tur="cozucu")
    cozum = coz(bolum, kosullar, zorunlu_ipucu=True)
    is_.bitir(adim, _cozum_ozeti(cozum))
    if cozum.durum != "cozumsuz":
        return {"uzlasma": None, "celisen_kosullar": [], "not": "Bu koşullarla çözüm var; açıklanacak çelişki yok."}
    istemci = IzleyenIstemci(istemci or istemci_kur(model), is_, kayit_hizinda=kayit_hizinda)
    return {
        "uzlasma": _uzlastir(is_, istemci, bolum, kosullar, cozum),
        "celisen_kosullar": cozum.celisen_kosullar,
    }


def kiyas_isi(
    is_: Is, bolum_no: int, istekler: list[str], kosul_listesi, model: str | None, kayit_hizinda: bool = False
) -> dict:
    """Program kurulduktan sonra kıyası ayrıca çalıştırır (planlarken açılmamışsa)."""
    bolum = bolum_yukle(bolum_no)
    kosullar = kosullari_oku(kosul_listesi)
    _referanslari_denetle(kosullar, bolum)
    istemci = IzleyenIstemci(istemci_kur(model), is_, kayit_hizinda=kayit_hizinda)
    return {"kiyas": _kiyasla(is_, istemci, bolum, istekler, kosullar), "model": _model_adi(istemci)}


def isit_isi(is_: Is, model: str | None) -> dict:
    """Modeli belleğe yükler (ilk çağrı yarım dakikayı bulabilir); sunumdan önce kullanılır."""
    istemci = istemci_kur(model)
    if getattr(istemci, "oynatma", False):
        adim = is_.adim("Kayıttan oynatma", "LLM çağrılmıyor; belleğe yüklenecek model yok")
        is_.bitir(adim, "Hazır")
        return {"model": _model_adi(istemci), "cevap": ""}
    if isinstance(istemci, KaydedenIstemci):
        istemci = istemci.ic  # ısıtma sorusu kayda girmesin ve her seferinde modele gitsin
    adim = is_.adim("Model yükleniyor", f"{_model_adi(istemci)} belleğe alınıyor; ilk çağrı yarım dakikayı bulabilir")
    cevap = istemci.sohbet(
        [{"role": "user", "content": "Türkiye'nin başkenti neresi? Yalnızca şehrin adını yaz."}]
    ).strip()
    is_.bitir(adim, f"Model hazır. Cevap: {cevap[:60]}")
    return {"model": _model_adi(istemci), "cevap": cevap[:200]}


# --- Ajanların istemleri ve sistem denetimi ----------------------------------------------------------


def ajan_istemleri(bolum_no: int) -> list[dict]:
    """Ajanlara bu bölüm için gerçekten gönderilen sistem istemleri ve istenen cevabın JSON şeması."""
    from planlayici.ajanlar import istemler
    from planlayici.ajanlar.ayristirici import llm_cikti_semasi
    from planlayici.ajanlar.dogrulayici import _KONTROL_SEMASI
    from planlayici.ajanlar.uzlastirici import _YAPISAL_SEMA
    from planlayici.sadece_llm.uretici import cevap_semasi

    bolum = bolum_yukle(bolum_no)
    return [
        {"ajan": "ayristirici", "istem": istemler.ayristirici_sistem_istemi(bolum), "sema": llm_cikti_semasi()},
        {"ajan": "dogrulayici", "istem": istemler.dogrulayici_sistem_istemi(bolum), "sema": _KONTROL_SEMASI},
        {"ajan": "uzlastirici", "istem": istemler.uzlastirici_sistem_istemi(bolum, True), "sema": _YAPISAL_SEMA},
        {"ajan": "sadece_llm", "istem": istemler.sadece_llm_sistem_istemi(bolum), "sema": cevap_semasi()},
    ]


def sistem_denetimi(sonuc_klasoru: Path | None = None) -> dict:
    """`python -m planlayici.kontrol` ile aynı denetim: Python, paketler, çözücü, ayarlar, LLM, demo kaydı."""
    from planlayici import kontrol

    baslangic = time.monotonic()
    bulgular = kontrol.denetle(sonuc_klasoru=sonuc_klasoru)
    return {
        "bulgular": [vars(b) for b in bulgular],
        "hata": sum(b.durum == "hata" for b in bulgular),
        "uyari": sum(b.durum == "uyari" for b in bulgular),
        "sure_sn": round(time.monotonic() - baslangic, 1),
    }


# --- Demo sayfası (yedek ya da paylaşmak için) ------------------------------------------------------


def sayfa_html(veri: dict) -> str:
    """Paneldeki durumu `python -m planlayici.demo`'nunkiyle aynı tek sayfalık HTML'e döker."""
    from planlayici.ajanlar.uzlastirici import OneriDegisikligi, UzlasmaOnerisi
    from planlayici.demo import sayfa
    from planlayici.sadece_llm.uretici import SadeceLLMSonucu

    bolum = bolum_yukle(int(veri.get("bolum", 1)))
    kosullar = kosullari_oku(veri.get("kosullar") or [])
    _referanslari_denetle(kosullar, bolum)
    # Ekrandaki program korunur: koşulları sağladığı için sayfaya da aynısı girer
    onceki = programi_oku(veri.get("atamalar"), bolum)
    cozum = coz(bolum, kosullar, kalite=bool(veri.get("kalite", True)), zorunlu_ipucu=True, onceki=onceki)
    uzlasma, uzlasma_notu, gevsetmeler = None, "", None
    if cozum.durum == "cozumsuz":
        gevsetmeler = cozucu_onerileri(bolum, kosullar, cozum.celisen_kosullar)
        u = veri.get("uzlasma") or yedek_uzlasma(bolum, kosullar, cozum)
        # Sayfa yalnızca önerinin metnini ve çözücünün denemesinin sonucunu gösterir
        degisiklikler = [
            OneriDegisikligi(str(d.get("metin", "")), str(d.get("eylem", "")), durum=str(d.get("durum", "")),
                             neden=str(d.get("neden", "")))
            for d in u.get("degisiklikler") or [] if isinstance(d, dict)
        ]
        uzlasma = UzlasmaOnerisi(
            str(u.get("aciklama", "")), [str(o) for o in u.get("oneriler", [])], degisiklikler
        )
        if u.get("kaynak") != "llm":
            uzlasma_notu = "LLM'siz: uzlaştırıcının kural tabanlı yedek açıklaması."
    kiyas = None
    k = veri.get("kiyas")
    if k:
        program = Program.model_validate({"atamalar": k["atamalar"]}) if k.get("atamalar") else None
        kiyas = SadeceLLMSonucu(
            program, "", k.get("hata"), cozum_yok_dedi=bool(k.get("cozum_yok_dedi")), aciklama=k.get("aciklama") or ""
        )
    return sayfa(
        bolum,
        [str(i) for i in veri.get("istekler") or []],
        kosullar,
        cozum,
        str(veri.get("kip") or "Panel"),
        [str(u) for u in veri.get("uyarilar") or []],
        uzlasma,
        kiyas,
        uzlasma_notu,
        gevsetmeler,
    )


# --- Deney sonuçları ---------------------------------------------------------------------------------


def sonuc_ozeti(klasor: Path, etiket: str | None = "faz3,faz4") -> dict:
    """sonuclar/ klasöründeki ölçümlerin özeti: geçerli program sayıları ve model kıyası.

    Sayılar `python -m planlayici.degerlendirme.rapor --model-kiyasi` ile aynı hesaptan gelir.
    """
    from planlayici.degerlendirme.rapor import _etiket_uyar, _ort_sapma, model_kiyas_verisi, sonuclari_yukle

    sonuclar = sonuclari_yukle(klasor) if Path(klasor).is_dir() else []
    d = {
        "klasor": str(klasor),
        "dosya_sayisi": len(sonuclar),
        "etiket": etiket,
        "etiketler": sorted({s["ayarlar"].get("etiket") for s in sonuclar} - {None, ""}),
        "programlar": {},
        "bolumler": [],
    }
    if not sonuclar:
        return d
    say = {y: {"kosu": 0, "senaryo": 0, "program": 0, "gecerli": 0} for y in ("zincir", "sadece_llm", "altin")}
    for s in sonuclar:
        a = s["ayarlar"]
        if a.get("set") not in ("senaryo", "senaryo2") or a.get("sinir") or not _etiket_uyar(s, etiket):
            continue
        if a.get("yontem") not in say:
            continue
        sayac = say[a["yontem"]]
        sayac["kosu"] += 1
        for sen in s.get("senaryolar", []):
            sayac["senaryo"] += 1
            if sen.get("program_var"):
                sayac["program"] += 1
                sayac["gecerli"] += bool(sen.get("gecerli"))
    d["programlar"] = say
    for no in BOLUMLER:
        v = model_kiyas_verisi(sonuclar, etiket, no)
        satirlar = []
        for satir in v["satirlar"]:
            hucreler = {}
            for model, degerler in satir["degerler"].items():
                ort = statistics.fmean(degerler) if degerler else None
                hucreler[model] = {
                    "ort": ort,
                    "sapma": statistics.stdev(degerler) if len(degerler) > 1 else None,
                    "n": len(degerler),
                    # Rapordaki tabloyla aynı yuvarlama (Python biçimlendirmesi)
                    "ort_metin": "–" if ort is None else f"{ort:.{satir['basamak']}f}",
                    "metin": _ort_sapma(degerler, satir["basamak"]),
                }
            satirlar.append({**{k: satir[k] for k in ("baslik", "alan", "basamak")}, "hucreler": hucreler})
        d["bolumler"].append({"no": no, "ad": BOLUMLER[no]["kisa_ad"], "modeller": v["modeller"], "satirlar": satirlar})
    return d
