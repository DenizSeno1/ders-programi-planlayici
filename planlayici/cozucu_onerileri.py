"""Çözücünün önerileri: çelişen her koşul için programı kurduran en küçük gevşetme (LLM'siz).

Uzlaştırıcı ajan (LLM) çelişkiyi anlatır ve öneri yazar; önerinin işe yarayıp yaramadığını çözücü dener
(planlayici/oneri_denetimi.py). Burada öneriyi bulan da çözücüdür (planlayici/cozucu/gevsetme.py):
günlük sınır en az kaç saat artmalı, yasaktan en az hangi saatler çıkmalı? LLM gerekmez, saniyenin
altında sürer ve bulunan gevşetmenin en küçüğü olduğu kanıtlanır. Metin de kuralla yazılır.

    cozum = coz(bolum, kosullar)
    for o in cozucu_onerileri(bolum, kosullar, cozum.celisen_kosullar):
        print(o.kosul, o.durum, o.metin)

Öneriler tek koşulluktur: her biri, öbür zorunlu koşullar aynen kalırken tek başına denenir. Gösterilmeden
önce koşulun yeni hali olağan çözücü yolundan bir kez daha geçirilir. Tercihler hesaba katılmaz (tercih
programı imkânsız kılmaz) ve hangi gevşetmenin kabul edilebilir olduğuna kullanıcı karar verir.
"""

from __future__ import annotations

from dataclasses import dataclass

from planlayici.alan import GUNLER, Bolum
from planlayici.cozucu import en_kucuk_gevsetme, zorunlular_saglanabilir_mi
from planlayici.kosullar import (
    AyniGunOlmasin,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    Kosul,
    ZamanYasak,
    ZamanZorunlu,
)


@dataclass
class CozucuOnerisi:
    """Çelişen bir koşul için çözücünün önerisi.

    durum:
      cozuyor    koşulun `yeni_kosul` haliyle program kuruluyor
      kismi      bu çelişkiyi gideriyor; ama koşullarda bundan bağımsız başka bir çelişki daha var
      gevsemez   daha gevşek bir hali yok ya da yetmiyor: kapatmak veya tercihe çevirmek gerekir
      belirsiz   çözücü süre sınırında karar veremedi
    """

    kosul: int  # koşul listesindeki sıra
    durum: str
    metin: str
    yeni_kosul: Kosul | None = None
    miktar: int = 0
    kanitli: bool = False  # bundan küçük bir gevşetmenin yetmediği kanıtlandı mı

    def sozluk(self) -> dict:
        return {
            "kosul": self.kosul,
            "durum": self.durum,
            "metin": self.metin,
            "yeni_kosul": self.yeni_kosul.model_dump() if self.yeni_kosul is not None else None,
            "miktar": self.miktar,
            "kanitli": self.kanitli,
        }


# --- Metin -----------------------------------------------------------------------------------------


def _ve(parcalar: list[str]) -> str:
    return parcalar[0] if len(parcalar) == 1 else ", ".join(parcalar[:-1]) + " ve " + parcalar[-1]


def _araliklar(saatler) -> str:
    """[9, 10, 14] → "09:00–11:00 ve 14:00–15:00" """
    parcalar: list[list[int]] = []
    for s in sorted(saatler):
        if parcalar and parcalar[-1][1] == s:
            parcalar[-1][1] = s + 1
        else:
            parcalar.append([s, s + 1])
    return _ve([f"{a:02d}:00–{b:02d}:00" for a, b in parcalar])


def _gunler(gunler) -> str:
    """["Cuma"] → "Cuma günü"; iki ve daha çok günde "günleri" """
    sirali = [g for g in GUNLER if g in set(gunler)]
    return _ve(sirali) + (" günü" if len(sirali) == 1 else " günleri")


def _zaman(gunler, saatler) -> str:
    """Gün × saat dilimi, "… ders olabilsin" cümlesinin zaman kısmı olarak."""
    if saatler is None:
        return _gunler(gunler)
    aralik = _araliklar(saatler) + " arasında"
    return aralik if gunler is None else f"{_gunler(gunler)} {aralik}"


def _zaman_metni(eski: ZamanYasak | ZamanZorunlu, yeni: ZamanYasak | ZamanZorunlu) -> str:
    yasak = isinstance(eski, ZamanYasak)
    e_gun, y_gun = set(eski.gunler or GUNLER), set(yeni.gunler or GUNLER)
    e_saat, y_saat = set(eski.saatler or range(9, 17)), set(yeni.saatler or range(9, 17))
    # Yasakta serbest kalan, izinde eklenen gün ve saatler
    gun_farki = e_gun - y_gun if yasak else y_gun - e_gun
    saat_farki = e_saat - y_saat if yasak else y_saat - e_saat
    if gun_farki and saat_farki:  # iki yönde birden: fark tek bir gün × saat dilimi değildir
        yeni_zaman = _zaman(yeni.gunler, yeni.saatler)
        return f"yasak yalnızca {yeni_zaman} kalsın" if yasak else f"dersler {yeni_zaman} olabilsin"
    if gun_farki:
        zaman = _zaman(gun_farki, eski.saatler)
    else:
        zaman = ("her gün " if eski.gunler is None else "") + _zaman(eski.gunler, saat_farki)
    de = "" if yasak else " da" if zaman.endswith("arasında") else " de"  # "günü de", "arasında da"
    return f"{zaman}{de} ders olabilsin"


def gevsetme_metni(eski: Kosul, yeni: Kosul, bolum: Bolum) -> str:
    """Koşulun neresinin nasıl gevşediği, kısa Türkçe cümle (koşulun hedefi yazılmaz)."""
    if isinstance(eski, (ZamanYasak, ZamanZorunlu)):
        return _zaman_metni(eski, yeni)
    if isinstance(eski, GunlukMaxSaat):
        return f"günlük sınır {eski.max_saat} yerine {yeni.max_saat} saat olsun"
    if isinstance(eski, DersBlok):
        return f"{eski.blok_uzunlugu} saatlik yerine {yeni.blok_uzunlugu} saatlik bloklar olsun"
    if isinstance(eski, DersDerslik):
        return f"derslik {bolum.derslik(eski.derslik_id).ad} yerine {bolum.derslik(yeni.derslik_id).ad} olsun"
    if isinstance(eski, AyniGunOlmasin):
        cikan = [d for d in eski.ders_idler if d not in yeni.ders_idler]
        return f"{_ve(cikan)} listeden çıksın; {_ve(yeni.ders_idler)} yine ayrı günlerde olsun"
    raise ValueError(f"gevşetilemeyen koşul tipi: {eski.tip}")


# --- Öneriler --------------------------------------------------------------------------------------


def _oneri(bolum: Bolum, kosullar: list[Kosul], i: int, celisen: list[int], sinir: float) -> CozucuOnerisi:
    g = en_kucuk_gevsetme(bolum, kosullar, i, sinir=sinir)
    durum = "cozuyor"
    if g.durum == "yetmiyor":
        kalan = [k for j, k in enumerate(kosullar) if j != i]
        if zorunlular_saglanabilir_mi(bolum, kalan, zaman_siniri_sn=sinir) is False:
            # Koşul kapatılsa da program yok: başka bir çelişki daha var. En azından bu çelişki giderilsin.
            g = en_kucuk_gevsetme(bolum, kosullar, i, [j for j in celisen if j != i], sinir=sinir)
            durum = "kismi"
    if g.durum == "belirsiz":
        return CozucuOnerisi(i, "belirsiz", "Çözücü süre sınırında bir gevşetme bulamadı.")
    if g.durum == "gevsetilemez":
        return CozucuOnerisi(i, "gevsemez", "Bu koşulun daha gevşek bir hali yok; kapatmak ya da tercihe çevirmek gerekir.")
    if g.durum == "yetmiyor":
        return CozucuOnerisi(i, "gevsemez", "Bu koşulu gevşetmek yetmiyor; kapatmak ya da tercihe çevirmek gerekir.")

    # Gevşetme kendi modelinde bulundu; koşulun yeni hali olağan yoldan da denenir
    yeni = list(kosullar)
    yeni[i] = g.yeni_kosul
    deneme = yeni if durum == "cozuyor" else [yeni[j] for j in celisen]
    if zorunlular_saglanabilir_mi(bolum, deneme, zaman_siniri_sn=sinir) is not True:
        return CozucuOnerisi(i, "belirsiz", "Çözücü bulduğu gevşetmeyi süre sınırında doğrulayamadı.")
    metin = gevsetme_metni(kosullar[i], g.yeni_kosul, bolum)
    return CozucuOnerisi(i, durum, metin[0].upper() + metin[1:], g.yeni_kosul, g.miktar, g.kanitli)


def oneri_cumlesi(o: CozucuOnerisi) -> str:
    """Önerinin sayfada ve komut satırında yazılan tam cümlesi."""
    if o.yeni_kosul is None:
        return o.metin
    cumle = o.metin + ("." if o.kanitli else " (daha küçük bir gevşetme de yetebilir; kanıtlanamadı).")
    if o.durum == "kismi":
        cumle += " Bu çelişkiyi giderir; ama koşullarda başka bir çelişki daha var."
    return cumle


def cozucu_onerileri(
    bolum: Bolum, kosullar: list[Kosul], celisen: list[int], sinir: float = 10.0
) -> list[CozucuOnerisi]:
    """Çelişen kümedeki her koşul için en küçük gevşetme, kümenin sırasıyla.

    `celisen`: `coz(...)` sonucundaki `celisen_kosullar`. `sinir` arama başına süredir (deterministik).
    """
    return [_oneri(bolum, kosullar, i, celisen, sinir) for i in celisen]
