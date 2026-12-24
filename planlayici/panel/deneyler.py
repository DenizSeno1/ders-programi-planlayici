"""Deney sonuçlarının dökümü: ortalamaların arkasındaki tek tek örnekler ve senaryolar.

Panelin Deney sonuçları sekmesi kullanır. Yeni ölçüm yapılmaz; sayılar `sonuclar/` klasöründeki
dosyalardan okunur ve `degerlendirme/rapor.py`'nin tablolarıyla aynı kurallarla sayılır.

Test setlerinin hataları burada görülebilir ama istem değiştirmek için kullanılmaz: o zaman ölçülen
başarı iyimser olur (docs/YAPILACAKLAR.md). İstemler geliştirme setine bakılarak düzeltilir.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from planlayici.degerlendirme.anlamsal import anlamsal_karsilastir
from planlayici.degerlendirme.hatalar import ACIKLAMALAR
from planlayici.degerlendirme.metrikler import hata_turleri
from planlayici.degerlendirme.rapor import _cozum_yok_dedi, _etiket_uyar, _llm, sonuclari_yukle
from planlayici.kosullar import kosullari_ayristir
from planlayici.panel.islemler import PanelHatasi, _aciklama, _senaryolar, altinla_esle, bolum_yukle

# Set adı → (başlık, bölüm, tür). Geliştirme setinde istem sürümleri (etiketler) yan yana gösterilir.
SETLER = {
    "yorumlama": ("Test seti, bölüm 1", 1, "yorumlama"),
    "yorumlama2": ("Test seti, bölüm 2", 2, "yorumlama"),
    "gelistirme": ("Geliştirme seti, bölüm 1", 1, "yorumlama"),
    "senaryo": ("Senaryolar, bölüm 1", 1, "senaryo"),
    "senaryo2": ("Senaryolar, bölüm 2", 2, "senaryo"),
}
_YONTEM_SIRASI = {"altin": 0, "zincir": 1, "sadece_llm": 2}
EN_COK_IHLAL = 6


def _sutun(sonuc: dict, etiketli: bool) -> tuple:
    a = sonuc["ayarlar"]
    yontem = a.get("yontem")
    kontrol = None if yontem != "zincir" else not a.get("llm_kontrol_yok")
    return (yontem, _llm(sonuc).get("model"), kontrol, a.get("etiket") if etiketli else None)


def _sutun_sozlugu(sutun: tuple, kosu: int) -> dict:
    yontem, model, kontrol, etiket = sutun
    return {
        "anahtar": "|".join("" if x is None else str(x) for x in sutun),
        "yontem": yontem, "model": model, "oz_kontrol": kontrol, "etiket": etiket, "kosu": kosu,
    }


def _kosul_metni(k, bolum) -> str:
    return _aciklama(k, bolum) + ("" if k.zorunlu else f" (tercih, ağırlık {k.agirlik})")


def _yanlis_tahminler(ornekler: list[dict], bolum) -> list[dict]:
    """Bir sütunda altınla eşleşmeyen tahminler; tekrarlarda aynı çıkanlar bir kez, sayısıyla."""
    grup: dict[str, dict] = {}
    for o in ornekler:
        if o["karsilastirma"]["tam_eslesme"]:
            continue
        tahmin, altin = kosullari_ayristir(o["tahmin"]), kosullari_ayristir(o["altin"])
        eslesen, eksik = altinla_esle(tahmin, altin)
        t = {
            "kosullar": [{"metin": _kosul_metni(k, bolum), "eslesti": e} for k, e in zip(tahmin, eslesen)],
            "eksik": [_kosul_metni(k, bolum) for k in eksik],
            "hata": o.get("hata"),
        }
        anahtar = repr(t)
        if anahtar not in grup:
            grup[anahtar] = t | {
                "kez": 0,
                "hata_turleri": list(hata_turleri(tahmin, altin)),
                # İkincil ölçüt: yazımı farklı ama anlamı altınla aynı
                "anlamca_dogru": anlamsal_karsilastir(tahmin, altin, bolum)["anlamsal_tam_eslesme"],
            }
        grup[anahtar]["kez"] += 1
    return sorted(grup.values(), key=lambda t: -t["kez"])


def _yorumlama_satirlari(sutunlar: dict[tuple, list[dict]], bolum) -> list[dict]:
    satirlar: dict[str, dict] = {}
    for sutun, kosular in sutunlar.items():
        anahtar = _sutun_sozlugu(sutun, 0)["anahtar"]
        ornekler: dict[str, list[dict]] = {}
        for s in kosular:
            for o in s["ornekler"]:
                ornekler.setdefault(o["id"], []).append(o)
        for kimlik, liste in ornekler.items():
            satir = satirlar.setdefault(kimlik, {
                "id": kimlik,
                "istek": liste[0]["istek"],
                "zorluk": liste[0].get("zorluk"),
                "altin": [_kosul_metni(k, bolum) for k in kosullari_ayristir(liste[0]["altin"])],
                "hucreler": {},
            })
            satir["hucreler"][anahtar] = {
                "kosu": len(liste),
                "dogru": sum(bool(o["karsilastirma"]["tam_eslesme"]) for o in liste),
                "yanlislar": _yanlis_tahminler(liste, bolum),
            }
    return list(satirlar.values())


def _senaryo_kosusu(sen: dict) -> dict:
    rapor = sen.get("rapor") or {}
    saglanan = rapor.get("kosul_sonuclari") or []
    return {
        "program_var": bool(sen.get("program_var")),
        "gecerli": bool(sen.get("gecerli")),
        "tam_uyumlu": bool(sen.get("tam_uyumlu")),
        "cozum_yok_dedi": _cozum_yok_dedi(sen),
        "kume_dogru": None if sen.get("celiski") is None else bool(sen["celiski"].get("dogru")),
        "ihlal_sayisi": len(rapor.get("temel_ihlaller") or []) if sen.get("program_var") else 0,
        "ihlaller": (rapor.get("temel_ihlaller") or [])[:EN_COK_IHLAL] if sen.get("program_var") else [],
        "saglanan": sum(bool(x) for x in saglanan) if sen.get("program_var") else None,
        "kosul_sayisi": len(saglanan),
        "aciklama": sen.get("aciklama"),
        "hata": sen.get("hata") or (sen.get("ek") or {}).get("hata"),
        "sure_sn": sen.get("sure_sn"),
    }


def _senaryo_satirlari(sutunlar: dict[tuple, list[dict]], bolum_no: int) -> list[dict]:
    tanimlar = {s["id"]: s for s in _senaryolar() if s["bolum"] == bolum_no}
    bolum = bolum_yukle(bolum_no)
    satirlar: dict[str, dict] = {}
    for sutun, kosular in sutunlar.items():
        anahtar = _sutun_sozlugu(sutun, 0)["anahtar"]
        for s in kosular:
            for sen in s["senaryolar"]:
                tanim = tanimlar.get(sen["id"], {})
                satir = satirlar.setdefault(sen["id"], {
                    "id": sen["id"],
                    "istekler": tanim.get("istekler", []),
                    "cozulebilir": bool(sen["cozulebilir"]),
                    "beklenen_celiski": sen.get("beklenen_celiski") or [],
                    "altin": [
                        _kosul_metni(k, bolum) for k in kosullari_ayristir(tanim.get("beklenen_kosullar", []))
                    ],
                    "hucreler": {},
                })
                h = satir["hucreler"].setdefault(anahtar, {"kosu": 0, "dogru": 0, "kume": None, "kosular": []})
                k = _senaryo_kosusu(sen)
                h["kosu"] += 1
                # Raporun senaryo tablosuyla aynı: çözülebilirde tam uyumlu program, çözülemezde
                # açıkça "çözüm yok" demek; çelişki kümesinin doğruluğu ayrıca sayılır.
                h["dogru"] += k["tam_uyumlu"] if satir["cozulebilir"] else k["cozum_yok_dedi"]
                if k["kume_dogru"] is not None and not satir["cozulebilir"]:
                    h["kume"] = (h["kume"] or 0) + k["kume_dogru"]
                h["kosular"].append(k)
    return list(satirlar.values())


def _dogal(kimlik: str) -> tuple[str, int]:
    """S2 < S10 sırası."""
    harf = kimlik.rstrip("0123456789")
    return harf, int(kimlik[len(harf):] or 0)


def _uyanlar(sonuclar: Iterable[dict], set_adi: str, etiket: str | None) -> list[dict]:
    return [
        s for s in sonuclar
        if s["ayarlar"].get("set") == set_adi
        and not s["ayarlar"].get("sinir")
        and (set_adi == "gelistirme" or _etiket_uyar(s, etiket))
    ]


def deney_dokumu(klasor: Path, set_adi: str = "yorumlama", etiket: str | None = "faz3,faz4") -> dict:
    """Bir setin her örneğinde (ya da senaryosunda) her yöntemin ve modelin kaç koşuda doğru yaptığı."""
    if set_adi not in SETLER:
        raise PanelHatasi(f"Bilinmeyen set: {set_adi}. Setler: {', '.join(SETLER)}")
    baslik, bolum_no, tur = SETLER[set_adi]
    sonuclar = sonuclari_yukle(klasor) if Path(klasor).is_dir() else []
    sutunlar: dict[tuple, list[dict]] = {}
    for s in _uyanlar(sonuclar, set_adi, etiket):
        sutunlar.setdefault(_sutun(s, etiketli=set_adi == "gelistirme"), []).append(s)
    sirali = dict(sorted(
        sutunlar.items(),
        key=lambda x: (_YONTEM_SIRASI.get(x[0][0], 9), x[0][3] or "", x[0][1] or "", bool(x[0][2])),
    ))
    satirlar = (
        _yorumlama_satirlari(sirali, bolum_yukle(bolum_no)) if tur == "yorumlama"
        else _senaryo_satirlari(sirali, bolum_no)
    )
    return {
        "set": set_adi,
        "ad": baslik,
        "tur": tur,
        "bolum": bolum_no,
        "etiket": None if set_adi == "gelistirme" else etiket,
        "setler": [
            {"set": s, "ad": SETLER[s][0], "tur": SETLER[s][2], "kosu": len(_uyanlar(sonuclar, s, etiket))}
            for s in SETLER
        ],
        "sutunlar": [_sutun_sozlugu(s, len(k)) for s, k in sirali.items()],
        "satirlar": sorted(satirlar, key=lambda s: _dogal(s["id"])),
        "hata_adlari": ACIKLAMALAR,
    }
