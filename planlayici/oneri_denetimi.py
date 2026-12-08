"""Uzlaşma önerilerini çözücüyle denetler: LLM önerir, çözücü doğrular.

Uzlaştırıcının her yapısal önerisi koşul listesine uygulanır ve CP-SAT'a yeniden verilir.
Temel kurallar ve zorunlu koşullar birlikte sağlanabiliyorsa öneri "cozuyor", yine çözüm yoksa
"cozmuyor" olur. Tercihler bu soruyu etkilemez (tercih programı imkânsız kılmaz), bu yüzden
denetim tek bir uygunluk aramasıdır: hızlıdır ve süre sınırına takılmaz. Zincirin geri kalanında
olduğu gibi burada da LLM'in yazdığı şey kullanıcıya ancak çözücüden geçtikten sonra
"doğrulandı" diye gösterilir.

Tercihe çevirme üzerine: önerilen koşul çelişen kümenin (en küçük çelişen küme) üyesidir. Kümenin
öbür koşulları zorunlu kaldıkça bu koşul hiçbir programda sağlanamaz; tercihe çevirmek kapatmakla
aynı programları verir. Bu yüzden ölçümün asıl sorusu "koşulu değiştirerek çözen öneri var mı?"dır
(docs/UZLASMA_DENETIMI.md).

    degisiklikler = Uzlastirici(istemci, bolum).oner(kosullar, celisen).degisiklikler
    onerileri_denetle(bolum, kosullar, degisiklikler)
    [d for d in degisiklikler if d.durum == "cozuyor"]
"""

from __future__ import annotations

import time
from collections import Counter

from planlayici.ajanlar.uzlastirici import EYLEMLER, OneriDegisikligi
from planlayici.alan import Bolum
from planlayici.cozucu import zorunlular_saglanabilir_mi
from planlayici.kosullar import Kosul

DURUMLAR = ("cozuyor", "cozmuyor", "belirsiz", "gecersiz", "denetlenemez", "denenmedi")


_COZEN_NEDENI = {
    "degistir": "Program kuruluyor; koşulun yeni hali de sağlanıyor.",
    # Çelişen kümenin öbür koşulları zorunlu kaldıkça bu koşul hiçbir programda sağlanamaz.
    "tercihe_cevir": "Program kuruluyor; ama çelişkinin öbür koşulları yerinde kaldıkça bu koşul "
    "tercih olarak da sağlanamaz.",
    "kapat": "Program kuruluyor; koşul tamamen kalkıyor.",
}


def oneriyi_uygula(kosullar: list[Kosul], d: OneriDegisikligi) -> list[Kosul]:
    """Önerinin değişikliğini yapılmış yeni bir koşul listesi döndürür (girdi değişmez)."""
    if d.eylem not in EYLEMLER or d.kosul is None or not 0 <= d.kosul < len(kosullar):
        raise ValueError(f"uygulanamayan öneri: {d.eylem!r}, koşul {d.kosul!r}")
    yeni = list(kosullar)
    if d.eylem == "kapat":
        del yeni[d.kosul]
    elif d.eylem == "tercihe_cevir":
        yeni[d.kosul] = yeni[d.kosul].model_copy(update={"zorunlu": False})
    else:
        if d.yeni_kosul is None:
            raise ValueError("değiştirme önerisinde yeni koşul yok")
        yeni[d.kosul] = d.yeni_kosul
    return yeni


def onerileri_denetle(
    bolum: Bolum,
    kosullar: list[Kosul],
    degisiklikler: list[OneriDegisikligi],
    zaman_siniri_sn: float = 10.0,
) -> float:
    """Henüz denenmemiş her öneriyi çözücüyle dener; `durum` ve `neden` alanlarını doldurur.

    `kosullar`, önerilerin numaralandığı listedir (uzlaştırıcıya verilen liste); önerilen koşullar
    onun çelişen kümesinden gelir. Geçen süreyi (sn) döndürür. Soru yalnızca "program kuruluyor
    mu?": tercihler ve kalite aşaması devreye girmez.
    """
    baslangic = time.monotonic()
    for d in degisiklikler:
        if d.durum != "denenmedi":
            continue
        kurulur = zorunlular_saglanabilir_mi(
            bolum, oneriyi_uygula(kosullar, d), zaman_siniri_sn=zaman_siniri_sn
        )
        if kurulur is True:
            d.durum, d.neden = "cozuyor", _COZEN_NEDENI[d.eylem]
        elif kurulur is False:
            d.durum, d.neden = "cozmuyor", "Bu değişiklikle de zorunlu koşulları sağlayan program yok."
        else:
            d.durum = "belirsiz"
            d.neden = f"Çözücü {zaman_siniri_sn:.0f} sn içinde karar veremedi."
    return time.monotonic() - baslangic



def denetim_ozeti(degisiklikler: list[OneriDegisikligi]) -> dict:
    """Durumların sayımı: {"toplam": n, "cozuyor": k, ...}."""
    sayim = Counter(d.durum for d in degisiklikler)
    return {"toplam": len(degisiklikler), **{durum: sayim.get(durum, 0) for durum in DURUMLAR}}
