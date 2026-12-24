"""En küçük gevşetme: çelişen bir koşul ne kadar gevşerse program kurulur? (LLM yok, deterministik)

Çelişen küme hangi koşulların birlikte sağlanamadığını söyler; ne yapılabileceğini söylemez. Burada
kümedeki tek bir koşul modele gevşetilebilir biçimiyle konur, öbür zorunlu koşullar aynen kalır ve
çözücü yeten en küçük gevşetmeyi arar. Sonuç yine şemadaki bir koşuldur (planlayici/kosullar.py):
aynı tip, aynı hedef, yalnızca daha gevşek.

    tip               nasıl gevşer                     "küçük"ün ölçüsü
    gunluk_max_saat   sınır artar                      kaç saat arttığı
    zaman_yasak       yasaktan gün / saat çıkar        serbest kalan gün × saat dilimi
    zaman_zorunlu     izinliye gün / saat eklenir      eklenen gün × saat dilimi
    ayni_gun_olmasin  listeden ders çıkar              çıkan ders sayısı
    ders_blok         başka blok uzunluğu              uzunluk farkı; adaylar sırayla denenir
    ders_derslik      başka uygun derslik              kapasite farkı; adaylar sırayla denenir
    bos_gun           daha gevşek bir hali yok         –

İlk dördünde arama tek bir en iyileme çözümüdür: en iyi çözüm bulunduysa "bundan küçüğü yetmiyor" da
kanıtlanmıştır (`kanitli`). Hiçbir şeyi kısıtlamayan bir "gevşetme" (ör. haftada 5 saat dersi olana
günde en çok 5 saat) koşulu kapatmakla aynıdır; gevşetme sayılmaz.

Zaman koşulları şemada gün × saat çarpımıdır. "Perşembe bütün gün, cuma sabah" tek koşulla yazılamadığı
için en küçük gevşetme bu biçimin içinde aranır.
"""

from __future__ import annotations

from typing import Literal

from ortools.sat.python import cp_model
from pydantic import BaseModel

from planlayici.alan import GUNLER, SAATLER, Bolum
from planlayici.cozucu.cpsat import _GUN_IDX, _hedef_dersleri, _kullanilan, _kur, _parametreler, _tutarli_mi
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    Kosul,
    ZamanYasak,
    ZamanZorunlu,
)

# Eşit küçüklükte iki gevşetmeden saatleri bitişik olan seçilir ("09:00–11:00", "09:00–10:00 ve 16:00–17:00"
# değil). Bu ikincil ölçüt asıl ölçünün önüne geçmesin diye asıl ölçü bu sayıyla çarpılır: 8 saatlik günde
# koşulun kalan saatleri ile değişen saatleri en çok 4'er ayrı parça olur.
_AGIRLIK = 9


class Gevsetme(BaseModel):
    """Bir koşulun en küçük gevşetmesi.

    durum:
      bulundu       `yeni_kosul` ile (verilen öbür koşullar aynen kalarak) program kuruluyor
      yetmiyor      koşulun hiçbir gevşek hali yetmiyor
      gevsetilemez  bu koşulun daha gevşek bir hali yok
      belirsiz      çözücü süre sınırında karar veremedi
    """

    kosul: int  # koşul listesindeki sıra
    durum: Literal["bulundu", "yetmiyor", "gevsetilemez", "belirsiz"]
    yeni_kosul: Kosul | None = None
    miktar: int = 0  # tipin ölçüsüyle (modül açıklaması)
    kanitli: bool = False  # bundan küçüğünün yetmediği kanıtlandı mı


def en_kucuk_gevsetme(
    bolum: Bolum,
    kosullar: list[Kosul],
    i: int,
    digerleri: list[int] | None = None,
    sinir: float = 10.0,
    tohum: int = 0,
    num_workers: int = 1,
) -> Gevsetme:
    """`i` sıradaki koşulun, `digerleri` aynen sağlanırken yeten en küçük gevşetmesi.

    `digerleri` verilmezse öbür zorunlu koşulların hepsidir (tercihler programı imkânsız kılmaz). Süre
    kalite aşamasındaki gibi deterministik zamanla sınırlanır: sonuç makinenin hızına bağlı değildir.
    """
    if digerleri is None:
        digerleri = [j for j, k in enumerate(kosullar) if j != i and k.zorunlu]
    kosul = kosullar[i]
    adaylar = _adaylar(kosul, bolum)
    if adaylar is not None:
        return _sirayla_dene(bolum, kosullar, i, digerleri, adaylar, sinir, tohum, num_workers)
    if isinstance(kosul, BosGun) or (isinstance(kosul, AyniGunOlmasin) and len(kosul.ders_idler) < 3):
        return Gevsetme(kosul=i, durum="gevsetilemez")

    k = _kur(bolum, kosullar, digerleri)
    for j in digerleri:
        k.model.add(k.e[j] == 1)
    if isinstance(kosul, (ZamanYasak, ZamanZorunlu)):
        kuruldu = _zaman_modeli(k, bolum, kosul)
    elif isinstance(kosul, GunlukMaxSaat):
        kuruldu = _sinir_modeli(k, bolum, kosul)
    else:
        kuruldu = _liste_modeli(k, kosul)
    if kuruldu is None:
        return Gevsetme(kosul=i, durum="gevsetilemez")
    amac, oku = kuruldu
    k.model.minimize(amac)
    solver = cp_model.CpSolver()
    _parametreler(solver, 4 * sinir, tohum, num_workers)
    solver.parameters.max_deterministic_time = max(sinir, 0.1)
    durum = solver.solve(k.model)
    if durum == cp_model.INFEASIBLE:
        return Gevsetme(kosul=i, durum="yetmiyor")
    if durum not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Gevsetme(kosul=i, durum="belirsiz")
    yeni, miktar = oku(solver)
    return Gevsetme(
        kosul=i, durum="bulundu", yeni_kosul=yeni, miktar=miktar, kanitli=durum == cp_model.OPTIMAL
    )


# --- Sırayla denenen adaylar ---------------------------------------------------------------------


def _adaylar(kosul: Kosul, bolum: Bolum) -> list[tuple[int, Kosul]] | None:
    """Sayılı seçeneği olan tiplerde (uzaklık, yeni koşul) adayları, yakından uzağa; öbürlerinde None."""
    if isinstance(kosul, DersBlok):
        saat = bolum.ders(kosul.ders_id).haftalik_saat
        uzunluklar = [u for u in range(2, saat + 1) if saat % u == 0 and u != kosul.blok_uzunlugu]
        return sorted(
            ((abs(u - kosul.blok_uzunlugu), kosul.model_copy(update={"blok_uzunlugu": u})) for u in uzunluklar),
            key=lambda x: (x[0], x[1].blok_uzunlugu),
        )
    if isinstance(kosul, DersDerslik):
        kapasite = bolum.derslik(kosul.derslik_id).kapasite
        return sorted(
            (
                (abs(r.kapasite - kapasite), kosul.model_copy(update={"derslik_id": r.id}))
                for r in bolum.uygun_derslikler(bolum.ders(kosul.ders_id))
                if r.id != kosul.derslik_id
            ),
            key=lambda x: (x[0], x[1].derslik_id),
        )
    return None


def _sirayla_dene(
    bolum: Bolum,
    kosullar: list[Kosul],
    i: int,
    digerleri: list[int],
    adaylar: list[tuple[int, Kosul]],
    sinir: float,
    tohum: int,
    num_workers: int,
) -> Gevsetme:
    if not adaylar:
        return Gevsetme(kosul=i, durum="gevsetilemez")
    kanitli = True
    for uzaklik, aday in adaylar:
        deneme = list(kosullar)
        deneme[i] = aday
        kurulur = _tutarli_mi(bolum, deneme, sorted([*digerleri, i]), sinir, tohum, num_workers)
        if kurulur:
            return Gevsetme(kosul=i, durum="bulundu", yeni_kosul=aday, miktar=uzaklik, kanitli=kanitli)
        kanitli = kanitli and kurulur is False
    return Gevsetme(kosul=i, durum="yetmiyor" if kanitli else "belirsiz")


# --- En iyileme modelleri: (amaç, çözümden (yeni koşul, miktar) okuyan işlev) ----------------------------


def _zaman_modeli(k, bolum: Bolum, kosul: ZamanYasak | ZamanZorunlu):
    m = k.model
    yasak = isinstance(kosul, ZamanYasak)
    gunler = range(len(GUNLER))
    eski_gunler = set(gunler) if kosul.gunler is None else {_GUN_IDX[g] for g in kosul.gunler}
    eski_saatler = set(SAATLER) if kosul.saatler is None else set(kosul.saatler)
    dersler = _hedef_dersleri(bolum, kosul.hedef_turu, kosul.hedef_id)

    # Koşulun yeni gün ve saatleri. Yasak yalnızca daralabilir, izin yalnızca genişleyebilir.
    gun = {g: m.new_bool_var(f"gevsek_gun_{g}") for g in gunler}
    saat = {s: m.new_bool_var(f"gevsek_saat_{s}") for s in SAATLER}
    for degisken, eski in ((gun, eski_gunler), (saat, eski_saatler)):
        for x, v in degisken.items():
            if (x in eski) != yasak:
                m.add(v == (0 if yasak else 1))
    dilim = {(g, s): m.new_bool_var(f"gevsek_{g}_{s}") for g in gunler for s in SAATLER}
    if yasak:
        m.add_bool_or(list(gun.values()))
        m.add_bool_or(list(saat.values()))
        for (g, s), v in dilim.items():
            m.add_implication(v, gun[g])
            m.add_implication(v, saat[s])
            if g in eski_gunler and s in eski_saatler:
                for d in dersler:
                    m.add(k.y[(d, g, s)] + gun[g] + saat[s] <= 2)
        miktar = len(eski_gunler) * len(eski_saatler) - sum(dilim.values())
    else:
        m.add(sum(gun.values()) + sum(saat.values()) < len(gun) + len(saat))  # her zaman serbest: koşul kalmaz
        for (g, s), v in dilim.items():
            m.add(v >= gun[g] + saat[s] - 1)
            for d in dersler:
                m.add(k.y[(d, g, s)] <= gun[g])
                m.add(k.y[(d, g, s)] <= saat[s])
        miktar = sum(dilim.values()) - len(eski_gunler) * len(eski_saatler)

    # Yasakta serbest kalabilecek, izinde eklenebilecek saatler
    degisen = {s: 1 - v if yasak else v for s, v in saat.items() if (s in eski_saatler) == yasak}
    baslar = []
    for ad, saatler in (("yeni", saat), ("degisen", degisen)):
        for s, v in saatler.items():
            b = m.new_bool_var(f"gevsek_parca_{ad}_{s}")
            m.add(b >= v - (saatler[s - 1] if s - 1 in saatler else 0))
            baslar.append(b)

    def oku(solver):
        yeni_gunler = {g for g in gunler if solver.value(gun[g])}
        yeni_saatler = {s for s in SAATLER if solver.value(saat[s])}
        yeni = kosul.model_copy(update={
            "gunler": kosul.gunler if yeni_gunler == eski_gunler
            else None if len(yeni_gunler) == len(GUNLER) else [GUNLER[g] for g in sorted(yeni_gunler)],
            "saatler": kosul.saatler if yeni_saatler == eski_saatler
            else None if len(yeni_saatler) == len(SAATLER) else sorted(yeni_saatler),
        })
        fark = len(eski_gunler) * len(eski_saatler) - len(yeni_gunler) * len(yeni_saatler)
        return yeni, abs(fark)

    return _AGIRLIK * miktar + sum(baslar), oku


def _sinir_modeli(k, bolum: Bolum, kosul: GunlukMaxSaat):
    m = k.model
    dersler = _hedef_dersleri(bolum, kosul.hedef_turu, kosul.hedef_id)
    toplam = sum(bolum.ders(d).haftalik_saat for d in dersler)
    en_cok = min(len(SAATLER), toplam) - 1  # bundan büyüğü hiçbir günü kısıtlamaz
    if kosul.max_saat >= en_cok:
        return None
    sinir = m.new_int_var(kosul.max_saat + 1, en_cok, "gevsek_sinir")
    for g in range(len(GUNLER)):
        m.add(sum(k.y[(d, g, s)] for d in dersler for s in SAATLER) <= sinir)

    def oku(solver):
        yeni = solver.value(sinir)
        return kosul.model_copy(update={"max_saat": yeni}), yeni - kosul.max_saat

    return sinir, oku


def _liste_modeli(k, kosul: AyniGunOlmasin):
    m = k.model
    kalir = {d: m.new_bool_var(f"gevsek_kalir_{d}") for d in kosul.ders_idler}
    m.add(sum(kalir.values()) >= 2)
    m.add(sum(kalir.values()) < len(kalir))
    for g in range(len(GUNLER)):
        sayilan = []
        for d, v in kalir.items():
            s = m.new_bool_var(f"gevsek_sayilan_{d}_{g}")
            m.add(s >= _kullanilan(k, d, g) + v - 1)
            sayilan.append(s)
        m.add(sum(sayilan) <= 1)

    def oku(solver):
        kalan = [d for d in kosul.ders_idler if solver.value(kalir[d])]
        return kosul.model_copy(update={"ders_idler": kalan}), len(kosul.ders_idler) - len(kalan)

    return len(kalir) - sum(kalir.values()), oku
