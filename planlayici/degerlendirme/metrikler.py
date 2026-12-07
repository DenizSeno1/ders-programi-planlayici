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


# --- Hata türleri (Faz 2: "hata türünü belirle") ------------------------------------

HATA_TURLERI = (
    "yanlis_tip",  # hedef doğru, koşul tipi yanlış
    "yanlis_hedef",  # tip doğru, hoca/grup/ders yanlış
    "gun_saat",  # tip ve hedef doğru; gunler/saatler yanlış
    "zorunlu_tercih",  # tip ve hedef doğru; zorunlu yanlış
    "deger",  # tip ve hedef doğru; max_saat, blok_uzunlugu ya da derslik_id yanlış
    "eksik_kosul",  # altında var, tahminde karşılığı yok
    "fazla_kosul",  # tahminde var, altında karşılığı yok
)
_HEDEF_DISI = set(_HEDEF_ALANLARI) | {"kaynak_metin", "agirlik"}


def _hedef(kosul) -> str:
    """Koşulun kimi/neyi kısıtladığı, tipten bağımsız (ör. "hoca:H1", "ders:BMT301")."""
    d = kosul.model_dump()
    if "ders_idler" in d:
        return "dersler:" + ",".join(sorted(d["ders_idler"]))
    if "ders_id" in d:
        return "ders:" + d["ders_id"]
    return f"{d['hedef_turu']}:{d['hedef_id']}"


def _alan_farklari(tahmin, altin) -> list[str]:
    """Tipi ve hedefi aynı iki koşulun hangi alan gruplarında ayrıldığı."""
    t, a = tahmin.model_dump(), altin.model_dump()

    def farkli(alan: str) -> bool:
        x, y = t.get(alan), a.get(alan)
        if isinstance(x, list) and isinstance(y, list):
            return sorted(x) != sorted(y)
        return x != y

    turler = []
    if farkli("gunler") or farkli("saatler"):
        turler.append("gun_saat")
    if farkli("zorunlu"):
        turler.append("zorunlu_tercih")
    if any(farkli(alan) for alan in (set(t) | set(a)) - _HEDEF_DISI - {"gunler", "saatler", "zorunlu"}):
        turler.append("deger")
    return turler


def hata_turleri(tahmin: list, altin: list) -> dict[str, int]:
    """Tam eşleşmeyen koşulları hata türlerine ayırır; yalnızca sıfırdan büyük sayılar döner.

    Önce kanonik olarak aynı koşullar düşülür. Kalanlar sırayla eşlenir: (1) tip ve hedef aynı
    → alan farkları (gun_saat, zorunlu_tercih, deger; bir çiftte birden fazlası olabilir);
    (2) hedef aynı, tip farklı → yanlis_tip; (3) tip aynı, hedef farklı → yanlis_hedef.
    Eşlenemeyen altın koşul eksik_kosul, eşlenemeyen tahmin fazla_kosul sayılır. Anlamca eşdeğer
    farklı yazımlar (ör. üç ders için ikişerli ayni_gun_olmasin) da hata görünür; bu kanonik
    eşleşmenin sınırıdır; ikincil ölçüt anlamsal eşleşme (anlamsal.py) bunları ayırır.
    """
    t_kalan = list(tahmin)
    t_anahtar = [kanonik(k) for k in t_kalan]
    a_kalan = []
    for a in altin:
        anahtar = kanonik(a)
        if anahtar in t_anahtar:
            i = t_anahtar.index(anahtar)
            del t_kalan[i], t_anahtar[i]
        else:
            a_kalan.append(a)

    sayac: Counter = Counter()
    gecisler = (
        ("alan", lambda t, a: t.tip == a.tip and _hedef(t) == _hedef(a)),
        ("yanlis_tip", lambda t, a: _hedef(t) == _hedef(a)),
        ("yanlis_hedef", lambda t, a: t.tip == a.tip),
    )
    for tur, uyuyor in gecisler:
        for a in list(a_kalan):
            i = next((i for i, t in enumerate(t_kalan) if uyuyor(t, a)), None)
            if i is None:
                continue
            t = t_kalan.pop(i)
            a_kalan.remove(a)
            if tur == "alan":
                sayac.update(_alan_farklari(t, a) or ["deger"])
            else:
                sayac[tur] += 1
    sayac["eksik_kosul"] += len(a_kalan)
    sayac["fazla_kosul"] += len(t_kalan)
    return {tur: sayac[tur] for tur in HATA_TURLERI if sayac[tur]}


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
        "hata_turleri": hata_turleri(tahmin, altin),
    }


def _toplam(sonuclar: list[dict]) -> dict:
    tp = sum(s["tp"] for s in sonuclar)
    fp = sum(s["fp"] for s in sonuclar)
    fn = sum(s["fn"] for s in sonuclar)
    p = tp / (tp + fp) if (tp + fp) else 1.0
    r = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    hatalar: Counter = Counter()
    for s in sonuclar:
        hatalar.update(s.get("hata_turleri", {}))
    return {
        "ornek_sayisi": len(sonuclar),
        "mikro_precision": p,
        "mikro_recall": r,
        "mikro_f1": f1,
        "tam_eslesme_orani": (sum(1 for s in sonuclar if s["tam_eslesme"]) / len(sonuclar))
        if sonuclar
        else 0.0,
        "tip_ve_hedef_eslesen": sum(s.get("tip_ve_hedef_eslesen", 0) for s in sonuclar),
        "hata_turleri": {tur: hatalar[tur] for tur in HATA_TURLERI},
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
