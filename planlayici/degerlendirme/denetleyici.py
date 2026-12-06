"""Bağımsız program denetleyicisi.

Çözücüden, ajanlardan ve LLM katmanından HİÇBİR şey import etmez: yalnızca alan modeli ve
koşul şemasına bakar. İki yöntemin (ajanlı hat ve sadece-LLM) programı da aynı denetleyiciyle
notlanır; böylece çözücü kendi kendini notlamaz.

Koşul anlamları planlayici/kosullar.py docstring'leriyle birebir aynıdır. Not: `ders_blok`
burada "dersin işlendiği her gün TAM blok_uzunlugu saat ve ardışık" diye uygulanır
(4 saatlik ders için blok=2 → 2+2; tek günde 4 saat sağlanmış sayılmaz).
"""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field, computed_field

from planlayici.alan import GUNLER, Bolum, Program
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    ZamanYasak,
    ZamanZorunlu,
)


class DenetimRaporu(BaseModel):
    """Bir programın denetim sonucu."""

    temel_ihlaller: list[str] = Field(default_factory=list)
    kosul_sonuclari: list[bool] = Field(default_factory=list)  # kosullar listesiyle aynı sırada
    zorunlu_uyum_orani: float = 1.0
    tercih_uyum_orani: float = 1.0
    kosul_uyum_orani: float = 1.0

    @computed_field  # type: ignore[prop-decorator]
    @property
    def gecerli(self) -> bool:
        """Hiçbir temel kural ihlal edilmemişse geçerli."""
        return not self.temel_ihlaller


# --- Yardımcılar -----------------------------------------------------------------


def _tekil_atamalar(program: Program) -> list:
    """Aynı (ders, gün, saat) tekrarlarını ayıklar; ilk görülen kalır."""
    görülen: set[tuple[str, str, int]] = set()
    sonuc = []
    for a in program.atamalar:
        anahtar = (a.ders_id, a.gun, a.saat)
        if anahtar not in görülen:
            görülen.add(anahtar)
            sonuc.append(a)
    return sonuc


def _ders_dilimleri(program: Program) -> dict[str, set[tuple[str, int]]]:
    """ders_id → {(gün, saat)}"""
    d: dict[str, set[tuple[str, int]]] = defaultdict(set)
    for a in program.atamalar:
        d[a.ders_id].add((a.gun, a.saat))
    return d


def _hedef_dersleri(kosul, bolum: Bolum) -> set[str]:
    """Koşulun hedefindeki derslerin id'leri (hoca/grup → tüm dersleri; ders → kendisi)."""
    if kosul.hedef_turu == "hoca":
        return {d.id for d in bolum.hoca_dersleri(kosul.hedef_id)}
    if kosul.hedef_turu == "grup":
        return {d.id for d in bolum.grup_dersleri(kosul.hedef_id)}
    return {kosul.hedef_id}


def _gunluk_saatler(dersler: set[str], dilimler: dict[str, set[tuple[str, int]]]) -> dict[str, int]:
    """gün → hedefin o günkü toplam ders saati."""
    sayac: dict[str, int] = defaultdict(int)
    for ders_id in dersler:
        for gun, _ in dilimler.get(ders_id, ()):
            sayac[gun] += 1
    return sayac


# --- Tek koşul ---------------------------------------------------------------------


def kosul_saglaniyor_mu(kosul, bolum: Bolum, program: Program | None) -> bool:
    """Koşul, programda sağlanıyor mu? Program None ise (geçersiz çıktı) sağlanmamıştır."""
    if program is None:
        return False
    dilimler = _ders_dilimleri(program)

    if isinstance(kosul, (ZamanYasak, ZamanZorunlu)):
        dersler = _hedef_dersleri(kosul, bolum)

        def kapsiyor(gun: str, saat: int) -> bool:
            return (kosul.gunler is None or gun in kosul.gunler) and (
                kosul.saatler is None or saat in kosul.saatler
            )

        dilim_listesi = [(g, s) for d in dersler for (g, s) in dilimler.get(d, ())]
        if isinstance(kosul, ZamanYasak):
            return not any(kapsiyor(g, s) for g, s in dilim_listesi)
        return all(kapsiyor(g, s) for g, s in dilim_listesi)

    if isinstance(kosul, DersBlok):
        gunluk: dict[str, list[int]] = defaultdict(list)
        for gun, saat in dilimler.get(kosul.ders_id, ()):
            gunluk[gun].append(saat)
        for saatler in gunluk.values():
            saatler.sort()
            ardisik = saatler[-1] - saatler[0] == len(saatler) - 1
            if len(saatler) != kosul.blok_uzunlugu or not ardisik:
                return False
        return True

    if isinstance(kosul, DersDerslik):
        return all(
            a.derslik_id == kosul.derslik_id
            for a in program.atamalar
            if a.ders_id == kosul.ders_id
        )

    if isinstance(kosul, GunlukMaxSaat):
        dersler = _hedef_dersleri(kosul, bolum)
        return all(n <= kosul.max_saat for n in _gunluk_saatler(dersler, dilimler).values())

    if isinstance(kosul, BosGun):
        dersler = _hedef_dersleri(kosul, bolum)
        dolu = _gunluk_saatler(dersler, dilimler)
        return any(dolu.get(g, 0) == 0 for g in GUNLER)

    if isinstance(kosul, AyniGunOlmasin):
        gorulen: set[str] = set()
        for ders_id in dict.fromkeys(kosul.ders_idler):  # tekrarları at, sırayı koru
            gunler = {g for g, _ in dilimler.get(ders_id, ())}
            if gunler & gorulen:
                return False
            gorulen |= gunler
        return True

    raise TypeError(f"Bilinmeyen koşul tipi: {type(kosul).__name__}")


# --- Temel kurallar ------------------------------------------------------------------


def _temel_ihlaller(bolum: Bolum, program: Program) -> list[str]:
    ihlaller: list[str] = []
    ders_idleri = {d.id for d in bolum.dersler}
    derslik_idleri = {r.id for r in bolum.derslikler}

    # Aynı ders aynı dilimde iki kez
    sayac: dict[tuple[str, str, int], int] = defaultdict(int)
    for a in program.atamalar:
        sayac[(a.ders_id, a.gun, a.saat)] += 1
    for (ders_id, gun, saat), n in sayac.items():
        if n > 1:
            ihlaller.append(f"Aynı ders aynı dilimde {n} kez: {ders_id} {gun} {saat}:00")

    atamalar = _tekil_atamalar(program)

    # Bilinmeyen id'ler
    bilinmeyen_ders = sorted({a.ders_id for a in atamalar if a.ders_id not in ders_idleri})
    for ders_id in bilinmeyen_ders:
        ihlaller.append(f"Bilinmeyen ders id: {ders_id}")
    bilinmeyen_derslik = sorted({a.derslik_id for a in atamalar if a.derslik_id not in derslik_idleri})
    for derslik_id in bilinmeyen_derslik:
        ihlaller.append(f"Bilinmeyen derslik id: {derslik_id}")

    # Çakışmalar (yalnızca bilinen dersler üzerinden)
    hoca_dilim: dict[tuple[str, str, int], list[str]] = defaultdict(list)
    grup_dilim: dict[tuple[str, str, int], list[str]] = defaultdict(list)
    derslik_dilim: dict[tuple[str, str, int], list[str]] = defaultdict(list)
    for a in atamalar:
        if a.ders_id not in ders_idleri:
            continue
        ders = bolum.ders(a.ders_id)
        hoca_dilim[(ders.hoca_id, a.gun, a.saat)].append(a.ders_id)
        grup_dilim[(ders.grup_id, a.gun, a.saat)].append(a.ders_id)
        derslik_dilim[(a.derslik_id, a.gun, a.saat)].append(a.ders_id)
    for ad, tablo in (
        ("Hoca", hoca_dilim),
        ("Grup", grup_dilim),
        ("Derslik", derslik_dilim),
    ):
        for (varlik, gun, saat), dersler in tablo.items():
            if len(dersler) > 1:
                ihlaller.append(
                    f"{ad} çakışması: {varlik} {gun} {saat}:00 diliminde {', '.join(sorted(dersler))}"
                )

    # Derslik tür/kapasite uygunluğu
    gorulen: set[tuple[str, str]] = set()
    for a in atamalar:
        if a.ders_id not in ders_idleri or a.derslik_id not in derslik_idleri:
            continue
        if (a.ders_id, a.derslik_id) in gorulen:
            continue
        gorulen.add((a.ders_id, a.derslik_id))
        uygun = {r.id for r in bolum.uygun_derslikler(bolum.ders(a.ders_id))}
        if a.derslik_id not in uygun:
            ihlaller.append(f"Derslik uygunsuz: {a.derslik_id} dersliği {a.ders_id} için tür/kapasite uyumsuz")

    # Eksik/fazla ders saati
    dilimler = _ders_dilimleri(program)
    for ders in bolum.dersler:
        n = len(dilimler.get(ders.id, ()))
        if n < ders.haftalik_saat:
            ihlaller.append(f"Eksik ders saati: {ders.id} {n}/{ders.haftalik_saat} saat atanmış")
        elif n > ders.haftalik_saat:
            ihlaller.append(f"Fazla ders saati: {ders.id} {n}/{ders.haftalik_saat} saat atanmış")

    return ihlaller


# --- Genel denetim ---------------------------------------------------------------------


def _oran(sonuclar: list[bool]) -> float:
    return sum(sonuclar) / len(sonuclar) if sonuclar else 1.0


def denetle(bolum: Bolum, program: Program | None, kosullar: list) -> DenetimRaporu:
    """Programı temel kurallara ve verilen koşullara göre denetler."""
    if program is None:
        sonuclar = [False] * len(kosullar)
        zorunlu = [s for s, k in zip(sonuclar, kosullar) if k.zorunlu]
        tercih = [s for s, k in zip(sonuclar, kosullar) if not k.zorunlu]
        return DenetimRaporu(
            temel_ihlaller=["Program üretilemedi (geçersiz çıktı)"],
            kosul_sonuclari=sonuclar,
            zorunlu_uyum_orani=_oran(zorunlu),
            tercih_uyum_orani=_oran(tercih),
            kosul_uyum_orani=_oran(sonuclar),
        )

    sonuclar = [kosul_saglaniyor_mu(k, bolum, program) for k in kosullar]
    zorunlu = [s for s, k in zip(sonuclar, kosullar) if k.zorunlu]
    tercih = [s for s, k in zip(sonuclar, kosullar) if not k.zorunlu]
    return DenetimRaporu(
        temel_ihlaller=_temel_ihlaller(bolum, program),
        kosul_sonuclari=sonuclar,
        zorunlu_uyum_orani=_oran(zorunlu),
        tercih_uyum_orani=_oran(tercih),
        kosul_uyum_orani=_oran(sonuclar),
    )
