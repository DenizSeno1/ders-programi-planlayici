"""Değerlendirme çalıştırıcıları (deney komutu: python -m planlayici.degerlendirme).

Çözücü/ajan/LLM katmanını import etmez: yöntemler çağrılabilir olarak dışarıdan verilir.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from planlayici.alan import Bolum, Program
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.degerlendirme.metrikler import yorumlama_karsilastir, yorumlama_ozeti
from planlayici.kosullar import Kosul, kanonik, kosullari_ayristir

SONUC_KLASORU = Path(__file__).resolve().parents[2] / "sonuclar"


@dataclass
class YontemCiktisi:
    """Bir yöntemin tek senaryodaki çıktısı.

    Yöntem fonksiyonu bunu ya da kısaca `(program, kosullar)` döndürebilir.

    - `celisen_kosullar`: yöntem "çözüm yok" dediyse birlikte sağlanamayan koşullar (yöntemin
      kendi yorumladığı koşul nesneleri). `None`: yöntem çelişki bildirmiyor (ör. sadece LLM);
      çelişki metriklerine katılmaz.
    - `aciklama`: kullanıcıya gösterilen metin (uzlaşma önerisi, LLM açıklaması ya da hata).
    - `ek`: teşhis için serbest bilgiler; sonuç dosyasına olduğu gibi yazılır.
    """

    program: Program | None
    kosullar: list = field(default_factory=list)
    celisen_kosullar: list | None = None
    aciklama: str | None = None
    ek: dict = field(default_factory=dict)


def _dict_listesi(kosullar: list) -> list[dict]:
    return [k.model_dump() for k in kosullar]


def _ortalama(degerler: list[float]) -> float | None:
    return sum(degerler) / len(degerler) if degerler else None


def _ciktiya_cevir(sonuc) -> YontemCiktisi:
    if isinstance(sonuc, YontemCiktisi):
        return sonuc
    program, kosullar = sonuc
    return YontemCiktisi(program, list(kosullar))


def celiski_karsilastir(bulunan: list | None, altin: list, beklenen: list[int]) -> dict | None:
    """Yöntemin bildirdiği çelişen koşulları altın koşulların indekslerine eşler.

    Eşleme yorumlama doğruluğundaki gibi `kanonik()` anahtarıyla yapılır: yöntem bir koşulu
    farklı yazdıysa (ör. "yalnızca salı" yerine "diğer günler yasak") eşleşmez.
    `dogru`: bildirilen küme beklenen kümeyle aynı (çözülebilir senaryoda: hiç bildirmemek).
    `bulunan` None ise (yöntem çelişki bildirmiyorsa) None döner.
    """
    if bulunan is None:
        return None
    anahtarlar = [kanonik(k) for k in altin]
    kullanilan: set[int] = set()
    eslesen: list[int] = []
    eslesmeyen = 0
    for k in bulunan:
        a = kanonik(k)
        i = next((j for j, x in enumerate(anahtarlar) if x == a and j not in kullanilan), None)
        if i is None:
            eslesmeyen += 1
        else:
            kullanilan.add(i)
            eslesen.append(i)
    eslesen.sort()
    return {
        "bildirdi": bool(bulunan),
        "altin_indeksleri": eslesen,
        "eslesmeyen": eslesmeyen,
        "dogru": eslesmeyen == 0 and eslesen == sorted(beklenen),
    }


def _dogrulama_ozeti(ornekler: list[dict]) -> dict | None:
    """Yorumlayıcı `deneme_sayisi`/`gecerli` bildirdiyse doğrulayıcı döngüsünün özeti."""
    ekler = [o["ek"] for o in ornekler if "deneme_sayisi" in (o.get("ek") or {})]
    if not ekler:
        return None
    return {
        "ortalama_deneme": sum(e["deneme_sayisi"] for e in ekler) / len(ekler),
        "ilk_denemede_gecerli_orani": sum(
            1 for e in ekler if e["deneme_sayisi"] == 1 and e.get("gecerli")
        ) / len(ekler),
        "gecersiz_kalan_sayisi": sum(1 for e in ekler if not e.get("gecerli")),
    }


def degerlendir_yorumlama(
    set_yolu: str | Path, yorumlayici: Callable[[str], list[Kosul]], bolum: Bolum | None = None
) -> dict:
    """JSONL test setindeki her isteği yorumlayıcıdan geçirip altın koşullarla karşılaştırır.

    Yorumlayıcı koşul listesi ya da `(koşullar, ek_bilgi_sözlüğü)` döndürebilir; ek bilgi
    örneğin `ek` alanına yazılır. Exception atarsa o örnek boş tahmin sayılır ve hata mesajı
    kaydedilir. Bölüm verilirse ikincil ölçüt anlamsal eşleşme de hesaplanır (anlamsal.py).
    """
    # Geç içe aktarma: paket yüklenirken anlamsal modülü yüklenmesin (python -m ... anlamsal uyarısı)
    from planlayici.degerlendirme.anlamsal import anlamsal_karsilastir

    ornekler: list[dict] = []
    for satir in Path(set_yolu).read_text(encoding="utf-8").splitlines():
        if not satir.strip():
            continue
        kayit = json.loads(satir)
        altin = kosullari_ayristir(kayit["beklenen"])
        hata = None
        ek = None
        baslangic = time.perf_counter()
        try:
            sonuc = yorumlayici(kayit["istek"])
            if isinstance(sonuc, tuple) and len(sonuc) == 2 and isinstance(sonuc[1], dict):
                sonuc, ek = sonuc
            tahmin = list(sonuc)
        except Exception as e:  # noqa: BLE001 - yöntemin her türlü hatası "boş tahmin" sayılır
            tahmin, hata = [], f"{type(e).__name__}: {e}"
        sure = time.perf_counter() - baslangic
        ornek = {
            "id": kayit["id"],
            "istek": kayit["istek"],
            "zorluk": kayit.get("zorluk"),
            "tahmin": _dict_listesi(tahmin),
            "altin": _dict_listesi(altin),
            "karsilastirma": yorumlama_karsilastir(tahmin, altin)
            | (anlamsal_karsilastir(tahmin, altin, bolum) if bolum is not None else {}),
            "hata": hata,
            "sure_sn": round(sure, 3),
        }
        if ek is not None:
            ornek["ek"] = ek
        ornekler.append(ornek)
    ozet = yorumlama_ozeti(ornekler)
    if bolum is not None:
        ozet["anlamsal_tam_eslesme_orani"] = _ortalama(
            [1.0 if o["karsilastirma"]["anlamsal_tam_eslesme"] else 0.0 for o in ornekler]
        )
    ozet["hatali_ornek_sayisi"] = sum(1 for o in ornekler if o["hata"])
    ozet["ortalama_sure_sn"] = _ortalama([o["sure_sn"] for o in ornekler])
    dogrulama = _dogrulama_ozeti(ornekler)
    if dogrulama is not None:
        ozet["dogrulama"] = dogrulama
    return {"ornekler": ornekler, "ozet": ozet}


def degerlendir_senaryolar(
    set_yolu: str | Path,
    bolum: Bolum,
    planlayici: Callable[[list[str]], YontemCiktisi | tuple[Program | None, list[Kosul]]],
) -> dict:
    """Senaryolardaki istekleri yönteme verir; dönen programı ALTIN koşullara göre denetler.

    Yöntemin kendi yorumladığı koşullar denetimde kullanılmaz (yalnızca teşhis için
    altınla karşılaştırılıp kaydedilir). Program None → geçersiz çıktı sayılır.

    Özet:
    - cozum_bulma_orani: çözülebilir senaryolarda temel kuralları ihlal etmeyen program oranı
    - tam_uyumlu_cozum_orani: ayrıca altın zorunlu koşulların hepsini sağlayan program oranı
    - ortalama_*_uyum: çözülebilir senaryolar üzerinden (program yoksa 0 sayılır)
    - cozulemezde_program_orani: çözülemez senaryoda yöntemin yine de program döndürme oranı
    - cozulemezde_hatasiz_program_orani: o programlardan tüm zorunlu koşulu ve temel kuralı
      sağlayanların oranı (olmaması gerekir; >0 ise senaryo etiketi şüphelidir)
    - celiski_tespit_orani: çözülemez senaryolarda yöntemin çelişen koşul bildirme oranı
    - celiski_dogru_orani: bildirilen kümenin beklenen çelişki kümesiyle aynı olma oranı
      (ikisi de yalnızca çelişki bildiren yöntemlerde; diğerlerinde None)
    """
    senaryolar = json.loads(Path(set_yolu).read_text(encoding="utf-8"))
    sonuclar: list[dict] = []
    for sen in senaryolar:
        altin = kosullari_ayristir(sen["beklenen_kosullar"])
        beklenen_celiski = sen.get("beklenen_celiski", [])
        hata = None
        baslangic = time.perf_counter()
        try:
            cikti = _ciktiya_cevir(planlayici(list(sen["istekler"])))
        except Exception as e:  # noqa: BLE001
            cikti, hata = YontemCiktisi(None), f"{type(e).__name__}: {e}"
        sure = time.perf_counter() - baslangic
        program = cikti.program
        rapor = denetle(bolum, program, altin)
        sonuclar.append(
            {
                "id": sen["id"],
                "cozulebilir": sen["cozulebilir"],
                "beklenen_celiski": beklenen_celiski,
                "program_var": program is not None,
                "gecerli": rapor.gecerli,
                "tam_uyumlu": rapor.gecerli and rapor.zorunlu_uyum_orani == 1.0,
                "rapor": rapor.model_dump(),
                "program": program.model_dump() if program is not None else None,
                "yorumlama": yorumlama_karsilastir(list(cikti.kosullar), altin),
                "celiski": celiski_karsilastir(cikti.celisen_kosullar, altin, beklenen_celiski),
                "aciklama": cikti.aciklama,
                "ek": cikti.ek,
                "hata": hata,
                "sure_sn": round(sure, 3),
            }
        )

    cozulebilir = [s for s in sonuclar if s["cozulebilir"]]
    cozulemez = [s for s in sonuclar if not s["cozulebilir"]]
    cozulemez_program = [s for s in cozulemez if s["program_var"]]
    celiskiler = [s["celiski"] for s in cozulemez if s["celiski"] is not None]
    ozet = {
        "senaryo_sayisi": len(sonuclar),
        "cozulebilir_sayisi": len(cozulebilir),
        "cozulemez_sayisi": len(cozulemez),
        "cozum_bulma_orani": _ortalama([float(s["gecerli"]) for s in cozulebilir]),
        "tam_uyumlu_cozum_orani": _ortalama([float(s["tam_uyumlu"]) for s in cozulebilir]),
        "ortalama_zorunlu_uyum": _ortalama([s["rapor"]["zorunlu_uyum_orani"] for s in cozulebilir]),
        "ortalama_tercih_uyum": _ortalama([s["rapor"]["tercih_uyum_orani"] for s in cozulebilir]),
        "ortalama_kosul_uyum": _ortalama([s["rapor"]["kosul_uyum_orani"] for s in cozulebilir]),
        "cozulemezde_program_orani": _ortalama([float(s["program_var"]) for s in cozulemez]),
        "cozulemezde_hatasiz_program_orani": _ortalama(
            [float(s["tam_uyumlu"]) for s in cozulemez_program]
        ),
        "celiski_tespit_orani": _ortalama([float(c["bildirdi"]) for c in celiskiler]),
        "celiski_dogru_orani": _ortalama([float(c["dogru"]) for c in celiskiler]),
        "ortalama_sure_sn": _ortalama([s["sure_sn"] for s in sonuclar]),
    }
    return {"senaryolar": sonuclar, "ozet": ozet}


def sonucu_kaydet(sonuc: dict, ad: str) -> Path:
    """sonuclar/<ad>_<zaman damgası>.json (UTF-8, ensure_ascii=False). Var olanın üzerine yazmaz."""
    SONUC_KLASORU.mkdir(parents=True, exist_ok=True)
    damga = datetime.now().strftime("%Y%m%d_%H%M%S")
    yol = SONUC_KLASORU / f"{ad}_{damga}.json"
    sira = 2
    while yol.exists():
        yol = SONUC_KLASORU / f"{ad}_{damga}_{sira}.json"
        sira += 1
    yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol
