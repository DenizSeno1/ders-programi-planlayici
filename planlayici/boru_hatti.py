"""Uçtan uca zincir: istek → ayrıştırıcı → doğrulayıcı → çözücü → (uzlaştırıcı → öneri denetimi).

    sonuc = planla(["Ahmet Hoca cuma gelemiyor"], bolum, istemci_olustur())

Çözüm yoksa uzlaştırıcının her yapısal önerisi çözücüyle denenir (planlayici/oneri_denetimi.py);
`sonuc.uzlasma.degisiklikler[i].durum` "cozuyor" ise o değişiklikle program kuruluyor.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from planlayici.ajanlar.ayristirici import Ayristirici
from planlayici.ajanlar.dogrulayici import Dogrulayici
from planlayici.ajanlar.uzlastirici import UzlasmaOnerisi, Uzlastirici
from planlayici.ajanlar.yorumlayici import YorumSonucu, yorumla
from planlayici.alan import Bolum, Program
from planlayici.cozucu import CozumSonucu, coz
from planlayici.kosullar import Kosul, referans_hatalari
from planlayici.llm.istemci import LLMIstemci
from planlayici.oneri_denetimi import onerileri_denetle


@dataclass
class PlanlamaSonucu:
    durum: str  # "cozuldu" | "cozumsuz" | "zaman_asimi"
    kosullar: list[Kosul]  # çözücüye giden koşullar (tüm isteklerden, sırayla)
    yorumlar: list[YorumSonucu]  # istek başına yorumlama sonucu
    cozum: CozumSonucu
    uzlasma: UzlasmaOnerisi | None = None  # yalnızca çözümsüzse
    uyarilar: list[str] = field(default_factory=list)


def isteklerden_kosullar(
    istekler: list[str],
    bolum: Bolum,
    istemci: LLMIstemci,
    llm_kontrol: bool = True,
    max_deneme: int = 3,
    ilerleme: Callable[[int, str, YorumSonucu | None], None] | None = None,
) -> tuple[list[Kosul], list[YorumSonucu], list[str]]:
    """Her isteği ajanlarla yorumlar; çözücüye verilebilecek koşulları toplar.

    `ilerleme(sira, istek, yorum)` verilirse her istekten önce `yorum=None` ile, sonra yorumla
    çağrılır (panel ilerlemeyi böyle gösterir).
    """
    ayristirici = Ayristirici(istemci, bolum)
    dogrulayici = Dogrulayici(istemci, bolum, llm_kontrol=llm_kontrol)
    kosullar: list[Kosul] = []
    yorumlar: list[YorumSonucu] = []
    uyarilar: list[str] = []
    for sira, istek in enumerate(istekler):
        if ilerleme is not None:
            ilerleme(sira, istek, None)
        yorum = yorumla(istek, ayristirici, dogrulayici, max_deneme=max_deneme)
        yorumlar.append(yorum)
        if ilerleme is not None:
            ilerleme(sira, istek, yorum)
        if not yorum.gecerli:
            uyarilar.append(f"'{istek}' tam doğrulanamadı: {'; '.join(yorum.hatalar)}")
        for k in yorum.kosullar:
            # Bölümde karşılığı olmayan koşul çözücüye gitmez (çözücü bilinmeyen id'de durur)
            hatalar = referans_hatalari(k, bolum)
            if hatalar:
                uyarilar.append(f"Koşul atlandı ({k.kaynak_metin or k.tip}): {'; '.join(hatalar)}")
            else:
                kosullar.append(k)
    return kosullar, yorumlar, uyarilar


def planla(
    istekler: list[str],
    bolum: Bolum,
    istemci: LLMIstemci,
    llm_kontrol: bool = True,
    max_deneme: int = 3,
    zaman_siniri_sn: float = 30.0,
    kalite: bool = False,
    kalite_siniri_sn: float = 15.0,
    oneri_denetimi: bool = True,
    zorunlu_ipucu: bool = False,
    onceki: Program | None = None,
) -> PlanlamaSonucu:
    kosullar, yorumlar, uyarilar = isteklerden_kosullar(
        istekler, bolum, istemci, llm_kontrol=llm_kontrol, max_deneme=max_deneme
    )
    cozum = coz(
        bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn, kalite=kalite, kalite_siniri_sn=kalite_siniri_sn,
        zorunlu_ipucu=zorunlu_ipucu, onceki=onceki,
    )
    uzlasma = None
    if cozum.durum == "cozumsuz":
        uzlasma = Uzlastirici(istemci, bolum).oner(
            kosullar, cozum.celisen_kosullar, cozum.temel_kurallar_cozumsuz
        )
        if oneri_denetimi:
            onerileri_denetle(bolum, kosullar, uzlasma.degisiklikler)
    return PlanlamaSonucu(
        durum=cozum.durum,
        kosullar=kosullar,
        yorumlar=yorumlar,
        cozum=cozum,
        uzlasma=uzlasma,
        uyarilar=uyarilar,
    )
