"""Anlamsal eşleşme (ikincil ölçüt): koşulları yazılışlarına göre değil, programa getirdikleri kısıta
göre karşılaştırır.

    python -m planlayici.degerlendirme.anlamsal --etiket faz3,faz4          # kayıtlı sonuçlardan
    python -m planlayici.degerlendirme.anlamsal --etiket faz4 --cikti anlamsal.md

Kanonik eşleşme (metrikler.py, ana ölçüt) koşulları alan alan karşılaştırır. Aynı anlamın farklı
yazılışını hata sayar:
  - saatler: null (bütün gün) ile [9, 10, ..., 16]
  - "yalnızca sabah" (zaman_zorunlu 9-12) ile "öğleden sonra olmasın" (zaman_yasak 13-16)
  - hoca ya da grup hedefi ile onun derslerine tek tek yazılmış koşullar
  - üç ders için tek ayni_gun_olmasin ile üç ikili ayni_gun_olmasin
Anlamsal karşılaştırma her koşulu çözücünün yorumladığı gibi (planlayici/cozucu/cpsat.py) atomlara
ayırır. İki koşul listesinin atom kümeleri aynıysa anlamca eşittirler:
  zaman_yasak, zaman_zorunlu  → ("yasak", ders, gün, saat, zorunlu): ders o dilime konamaz
  ders_derslik                → ("derslik", ders, derslik, zorunlu)
  ders_blok                   → ("blok", ders, uzunluk, zorunlu)
  gunluk_max_saat             → ("gunluk_max", dersler, max_saat, zorunlu)
  bos_gun                     → ("bos_gun", dersler, zorunlu)
  ayni_gun_olmasin            → ("ayri_gun", (ders1, ders2), zorunlu), her ikili için
Hedefler (hoca, grup) derslerine açılır. Aynı atom hem zorunlu hem tercih olarak varsa tercih olanı
düşer. Bölümde olmayan kimlik içeren koşul hiçbir şeyle eşleşmeyen bir atom verir.

Sınırlar: Zorunlu koşullarda atom kümeleri aynıysa çözücünün kabul ettiği programlar da aynıdır.
Tercihlerde istenen aynıdır ama ceza yapısı değişebilir (bir tercih yerine üç ikili tercih). Ağırlık
karşılaştırılmaz. Kanonik eşleşme anlamsal eşleşmeyi gerektirir; tersi gerekmez.
"""

from __future__ import annotations

import argparse
import statistics
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from planlayici.alan import GUNLER, SAATLER, Bolum
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    ZamanYasak,
    ZamanZorunlu,
    kanonik,
    kosullari_ayristir,
)


def _hedef_dersleri(bolum: Bolum, hedef_turu: str, hedef_id: str) -> list[str] | None:
    try:
        if hedef_turu == "ders":
            return [bolum.ders(hedef_id).id]
        if hedef_turu == "hoca":
            bolum.hoca(hedef_id)
            return [d.id for d in bolum.hoca_dersleri(hedef_id)]
        bolum.grup(hedef_id)
        return [d.id for d in bolum.grup_dersleri(hedef_id)]
    except KeyError:
        return None


def anlam_atomlari(kosullar: list, bolum: Bolum) -> frozenset:
    """Koşul listesinin anlamı: atom kümesi (bkz. modül açıklaması)."""
    ders_ids = {d.id for d in bolum.dersler}
    derslik_ids = {r.id for r in bolum.derslikler}
    atomlar: set[tuple] = set()
    for k in kosullar:
        z = k.zorunlu
        gecersiz = ("gecersiz", kanonik(k))
        if isinstance(k, (ZamanYasak, ZamanZorunlu)):
            dersler = _hedef_dersleri(bolum, k.hedef_turu, k.hedef_id)
            if dersler is None:
                atomlar.add(gecersiz)
                continue
            gunler = set(GUNLER) if k.gunler is None else set(k.gunler)
            saatler = set(SAATLER) if k.saatler is None else set(k.saatler)
            yasak = isinstance(k, ZamanYasak)
            for d in dersler:
                for g in GUNLER:
                    for s in SAATLER:
                        if (g in gunler and s in saatler) == yasak:  # yasak dilim ya da izinli kümenin dışı
                            atomlar.add(("yasak", d, g, s, z))
        elif isinstance(k, DersDerslik):
            ok = k.ders_id in ders_ids and k.derslik_id in derslik_ids
            atomlar.add(("derslik", k.ders_id, k.derslik_id, z) if ok else gecersiz)
        elif isinstance(k, DersBlok):
            atomlar.add(("blok", k.ders_id, k.blok_uzunlugu, z) if k.ders_id in ders_ids else gecersiz)
        elif isinstance(k, (GunlukMaxSaat, BosGun)):
            dersler = _hedef_dersleri(bolum, k.hedef_turu, k.hedef_id)
            if dersler is None:
                atomlar.add(gecersiz)
            elif isinstance(k, GunlukMaxSaat):
                atomlar.add(("gunluk_max", tuple(sorted(dersler)), k.max_saat, z))
            else:
                atomlar.add(("bos_gun", tuple(sorted(dersler)), z))
        elif isinstance(k, AyniGunOlmasin):
            if not set(k.ders_idler) <= ders_ids:
                atomlar.add(gecersiz)
                continue
            for a, b in combinations(sorted(set(k.ders_idler)), 2):
                atomlar.add(("ayri_gun", (a, b), z))
        else:  # pragma: no cover
            raise ValueError(f"Bilinmeyen koşul tipi: {k!r}")
    # Zorunlu atom aynı atomun tercihini kapsar
    return frozenset(a for a in atomlar if not (a[-1] is False and (*a[:-1], True) in atomlar))


def anlamsal_karsilastir(tahmin: list, altin: list, bolum: Bolum) -> dict:
    t, a = anlam_atomlari(tahmin, bolum), anlam_atomlari(altin, bolum)
    return {"anlamsal_tam_eslesme": t == a, "eksik_atom": len(a - t), "fazla_atom": len(t - a)}


# --- Kayıtlı sonuçlardan yeniden hesap ---------------------------------------------------------


def sonuc_bolumu(sonuc: dict) -> Bolum:
    """Sonuç dosyasının bölüm verisi: setin kendi bölümü (ayarlar.veri'deki yol başka makinede
    geçersiz olabileceği için yalnızca set adına bakılır)."""
    from planlayici.degerlendirme.__main__ import SET_VERISI, VARSAYILAN_VERI

    return Bolum.yukle(SET_VERISI.get(sonuc["ayarlar"]["set"], VARSAYILAN_VERI))


def yeniden_hesapla(sonuc: dict, bolum: Bolum) -> dict:
    """Bir yorumlama sonuç dosyası için örnek bazında kanonik ve anlamsal tam eşleşme."""
    ornekler = []
    for o in sonuc["ornekler"]:
        tahmin = kosullari_ayristir(o["tahmin"])
        altin = kosullari_ayristir(o["altin"])
        ornekler.append({
            "id": o["id"],
            "kanonik": bool(o["karsilastirma"]["tam_eslesme"]),
            "anlamsal": anlamsal_karsilastir(tahmin, altin, bolum)["anlamsal_tam_eslesme"],
        })
    n = len(ornekler) or 1
    return {
        "ornekler": ornekler,
        "kanonik_orani": sum(o["kanonik"] for o in ornekler) / n,
        "anlamsal_orani": sum(o["anlamsal"] for o in ornekler) / n,
    }


def _ort_sapma(degerler: list[float]) -> str:
    if len(degerler) == 1:
        return f"{degerler[0]:.2f}"
    return f"{statistics.fmean(degerler):.2f} ± {statistics.stdev(degerler):.2f}"


def anlamsal_tablosu(sonuclar: list[dict]) -> str:
    """Yorumlama koşularını (set, model, öz-kontrol) gruplarına ayırıp iki ölçütü yan yana koyar."""
    from planlayici.degerlendirme.__main__ import YORUMLAMA_SETLERI

    gruplar: dict[tuple, list[dict]] = defaultdict(list)
    bolumler: dict[str, Bolum] = {}
    for s in sonuclar:
        a = s["ayarlar"]
        if a.get("set") not in YORUMLAMA_SETLERI or a.get("yontem") != "zincir" or a.get("sinir"):
            continue
        if a["set"] not in bolumler:
            bolumler[a["set"]] = sonuc_bolumu(s)
        llm = (s.get("ortam") or {}).get("llm") or {}
        anahtar = (a["set"], llm.get("model") or "?", "kapalı" if a.get("llm_kontrol_yok") else "açık")
        gruplar[anahtar].append(yeniden_hesapla(s, bolumler[a["set"]]))
    if not gruplar:
        return "Henüz yorumlama sonucu yok."
    satirlar = [
        "| Set | Model | Öz-kontrol | Koşu | Kanonik tam eşleşme | Anlamsal tam eşleşme "
        "| Yalnızca anlamca doğru (koşu sayısı) | Kanonik doğru, anlamca yanlış |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for anahtar in sorted(gruplar):
        kosular = gruplar[anahtar]
        yalniz_anlam: Counter = Counter()
        ters = 0
        for k in kosular:
            for o in k["ornekler"]:
                if o["anlamsal"] and not o["kanonik"]:
                    yalniz_anlam[o["id"]] += 1
                ters += o["kanonik"] and not o["anlamsal"]
        farklar = ", ".join(f"{i} ({n}/{len(kosular)})" for i, n in sorted(yalniz_anlam.items())) or "–"
        set_adi, model, kontrol = anahtar
        satirlar.append(
            f"| {set_adi} | {model} | {kontrol} | {len(kosular)} "
            f"| {_ort_sapma([k['kanonik_orani'] for k in kosular])} "
            f"| {_ort_sapma([k['anlamsal_orani'] for k in kosular])} | {farklar} | {ters} |"
        )
    return "\n".join(satirlar)


def main() -> None:
    from planlayici.degerlendirme.calistir import SONUC_KLASORU
    from planlayici.degerlendirme.rapor import _etiket_uyar, sonuclari_yukle

    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.anlamsal")
    ap.add_argument("--klasor", default=str(SONUC_KLASORU), help="sonuç klasörü")
    ap.add_argument("--etiket", help="yalnızca bu etiketli sonuçlar; virgülle birden çok")
    ap.add_argument("--cikti", help="tabloyu bu dosyaya da yaz (UTF-8)")
    args = ap.parse_args()
    sonuclar = [s for s in sonuclari_yukle(args.klasor) if _etiket_uyar(s, args.etiket)]
    metin = anlamsal_tablosu(sonuclar)
    print(metin)
    if args.cikti:
        Path(args.cikti).write_text(metin + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
