"""Yorumlama döngüsü: ayrıştır -> doğrula -> hata varsa geri bildirimle tekrar."""

from __future__ import annotations

from dataclasses import dataclass, field

from planlayici.ajanlar.ayristirici import AyristirmaHatasi, Ayristirici
from planlayici.ajanlar.dogrulayici import Dogrulayici
from planlayici.kosullar import Kosul


@dataclass
class YorumSonucu:
    kosullar: list[Kosul]
    gecerli: bool
    deneme_sayisi: int
    hatalar: list[str] = field(default_factory=list)


def yorumla(
    istek: str, ayristirici: Ayristirici, dogrulayici: Dogrulayici, max_deneme: int = 3
) -> YorumSonucu:
    son_kosullar: list[Kosul] = []
    hatalar: list[str] = []
    geri_bildirim: list[str] | None = None
    onceki: str | None = None
    deneme = 0
    for deneme in range(1, max_deneme + 1):
        try:
            kosullar = ayristirici.ayristir(istek, geri_bildirim, onceki)
        except AyristirmaHatasi as e:
            hatalar = list(e.hatalar)
            geri_bildirim, onceki = hatalar, e.ham_cevap
            continue
        son_kosullar = kosullar
        sonuc = dogrulayici.dogrula(istek, kosullar)
        if sonuc.gecerli:
            return YorumSonucu(kosullar, True, deneme, [])
        hatalar = list(sonuc.hatalar)
        geri_bildirim, onceki = hatalar, ayristirici.son_ham_cevap
    return YorumSonucu(son_kosullar, False, deneme, hatalar)
