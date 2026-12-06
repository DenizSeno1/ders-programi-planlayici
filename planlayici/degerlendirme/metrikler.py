"""Yorumlama doğruluğu metrikleri: üretilen koşullar ↔ altın koşullar."""

from __future__ import annotations

import json
from collections import Counter

from planlayici.kosullar import kanonik

# tip_ve_hedef anahtarına yalnızca bu alanlar girer (gün/saat/zorunlu/değer alanları girmez)
_HEDEF_ALANLARI = ("tip", "hedef_turu", "hedef_id", "ders_id", "ders_idler")


def _tip_ve_hedef(kosul) -> str:
    d = kosul.model_dump(include=set(_HEDEF_ALANLARI))
    for k, v in d.items():
        if isinstance(v, list):
            d[k] = sorted(v)
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def _kesisim(a: list[str], b: list[str]) -> int:
    return sum((Counter(a) & Counter(b)).values())


def yorumlama_karsilastir(tahmin: list, altin: list) -> dict:
    """Çoklu küme karşılaştırması (kanonik anahtarlarla).

    Boş/boş → tam eşleşme, f1=1. Tahmin boş, altın dolu → precision 1 (yanlış iddia yok),
    recall 0, f1 0. Altın boş, tahmin dolu → precision 0, recall 1, f1 0.
    """
    t = [kanonik(k) for k in tahmin]
    a = [kanonik(k) for k in altin]
    tp = _kesisim(t, a)
    fp = len(t) - tp
    fn = len(a) - tp
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "tam_eslesme": fp == 0 and fn == 0,
        # Teşhis: tip + hedef/ders alanı aynı olan koşul sayısı (gün/saat/zorunlu farklı olabilir)
        "tip_ve_hedef_eslesen": _kesisim(
            [_tip_ve_hedef(k) for k in tahmin], [_tip_ve_hedef(k) for k in altin]
        ),
    }


def _toplam(sonuclar: list[dict]) -> dict:
    tp = sum(s["tp"] for s in sonuclar)
    fp = sum(s["fp"] for s in sonuclar)
    fn = sum(s["fn"] for s in sonuclar)
    p = tp / (tp + fp) if (tp + fp) else 1.0
    r = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    return {
        "ornek_sayisi": len(sonuclar),
        "mikro_precision": p,
        "mikro_recall": r,
        "mikro_f1": f1,
        "tam_eslesme_orani": (sum(1 for s in sonuclar if s["tam_eslesme"]) / len(sonuclar))
        if sonuclar
        else 0.0,
        "tip_ve_hedef_eslesen": sum(s.get("tip_ve_hedef_eslesen", 0) for s in sonuclar),
    }


def yorumlama_ozeti(sonuclar: list[dict]) -> dict:
    """Örnek sonuçlarından mikro ortalama ve zorluk kırılımı.

    Her sonuç ya doğrudan `yorumlama_karsilastir` çıktısıdır ya da `"karsilastirma"` anahtarı
    altında onu taşır; `"zorluk"` anahtarı (varsa) kırılım için kullanılır.
    """
    ciplak = [(s.get("karsilastirma", s), s.get("zorluk")) for s in sonuclar]
    ozet = _toplam([c for c, _ in ciplak])
    kirilim: dict[str, dict] = {}
    for zorluk in dict.fromkeys(z for _, z in ciplak if z):
        kirilim[zorluk] = _toplam([c for c, z in ciplak if z == zorluk])
    ozet["zorluga_gore"] = kirilim
    return ozet
