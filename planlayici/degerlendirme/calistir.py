"""Değerlendirme çalıştırıcıları (fonksiyonlar; CLI ayrıca eklenecek).

Çözücü/ajan/LLM katmanını import etmez: yöntemler çağrılabilir olarak dışarıdan verilir.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from planlayici.alan import Bolum, Program
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.degerlendirme.metrikler import yorumlama_karsilastir, yorumlama_ozeti
from planlayici.kosullar import Kosul, kosullari_ayristir

SONUC_KLASORU = Path(__file__).resolve().parents[2] / "sonuclar"


def _dict_listesi(kosullar: list) -> list[dict]:
    return [k.model_dump() for k in kosullar]


def _ortalama(degerler: list[float]) -> float | None:
    return sum(degerler) / len(degerler) if degerler else None


def degerlendir_yorumlama(set_yolu: str | Path, yorumlayici: Callable[[str], list[Kosul]]) -> dict:
    """JSONL test setindeki her isteği yorumlayıcıdan geçirip altın koşullarla karşılaştırır.

    Yorumlayıcı exception atarsa o örnek boş tahmin sayılır ve hata mesajı kaydedilir.
    """
    ornekler: list[dict] = []
    for satir in Path(set_yolu).read_text(encoding="utf-8").splitlines():
        if not satir.strip():
            continue
        kayit = json.loads(satir)
        altin = kosullari_ayristir(kayit["beklenen"])
        hata = None
        baslangic = time.perf_counter()
        try:
            tahmin = list(yorumlayici(kayit["istek"]))
        except Exception as e:  # noqa: BLE001 - yöntemin her türlü hatası "boş tahmin" sayılır
            tahmin, hata = [], f"{type(e).__name__}: {e}"
        sure = time.perf_counter() - baslangic
        ornekler.append(
            {
                "id": kayit["id"],
                "istek": kayit["istek"],
                "zorluk": kayit.get("zorluk"),
                "tahmin": _dict_listesi(tahmin),
                "altin": _dict_listesi(altin),
                "karsilastirma": yorumlama_karsilastir(tahmin, altin),
                "hata": hata,
                "sure_sn": round(sure, 3),
            }
        )
    ozet = yorumlama_ozeti(ornekler)
    ozet["hatali_ornek_sayisi"] = sum(1 for o in ornekler if o["hata"])
    return {"ornekler": ornekler, "ozet": ozet}


def degerlendir_senaryolar(
    set_yolu: str | Path,
    bolum: Bolum,
    planlayici: Callable[[list[str]], tuple[Program | None, list[Kosul]]],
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
    """
    senaryolar = json.loads(Path(set_yolu).read_text(encoding="utf-8"))
    sonuclar: list[dict] = []
    for sen in senaryolar:
        altin = kosullari_ayristir(sen["beklenen_kosullar"])
        hata = None
        baslangic = time.perf_counter()
        try:
            program, yontem_kosullari = planlayici(list(sen["istekler"]))
        except Exception as e:  # noqa: BLE001
            program, yontem_kosullari, hata = None, [], f"{type(e).__name__}: {e}"
        sure = time.perf_counter() - baslangic
        rapor = denetle(bolum, program, altin)
        sonuclar.append(
            {
                "id": sen["id"],
                "cozulebilir": sen["cozulebilir"],
                "beklenen_celiski": sen.get("beklenen_celiski", []),
                "program_var": program is not None,
                "gecerli": rapor.gecerli,
                "tam_uyumlu": rapor.gecerli and rapor.zorunlu_uyum_orani == 1.0,
                "rapor": rapor.model_dump(),
                "program": program.model_dump() if program is not None else None,
                "yorumlama": yorumlama_karsilastir(list(yontem_kosullari), altin),
                "hata": hata,
                "sure_sn": round(sure, 3),
            }
        )

    cozulebilir = [s for s in sonuclar if s["cozulebilir"]]
    cozulemez = [s for s in sonuclar if not s["cozulebilir"]]
    cozulemez_program = [s for s in cozulemez if s["program_var"]]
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
    }
    return {"senaryolar": sonuclar, "ozet": ozet}


def sonucu_kaydet(sonuc: dict, ad: str) -> Path:
    """sonuclar/<ad>_<zaman damgası>.json (UTF-8, ensure_ascii=False)."""
    SONUC_KLASORU.mkdir(parents=True, exist_ok=True)
    damga = datetime.now().strftime("%Y%m%d_%H%M%S")
    yol = SONUC_KLASORU / f"{ad}_{damga}.json"
    yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol
