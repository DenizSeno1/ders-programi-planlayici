"""CP-SAT cozucu testleri (degerlendirme modulunden bagimsiz kendi denetimiyle)."""

from collections import Counter, defaultdict
from pathlib import Path

import pytest

from planlayici.alan import GUNLER, Bolum, Program
from planlayici.cozucu import CozumSonucu, coz, zorunlular_saglanabilir_mi
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    ZamanYasak,
    ZamanZorunlu,
)

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


# --- Yardimcilar ---------------------------------------------------------------


def temel_kurallari_kontrol(bolum: Bolum, program: Program) -> None:
    sayac = Counter(a.ders_id for a in program.atamalar)
    for d in bolum.dersler:
        assert sayac[d.id] == d.haftalik_saat, d.id
    uygun = {d.id: {r.id for r in bolum.uygun_derslikler(d)} for d in bolum.dersler}
    derslik, hoca, grup, ders_dilim = Counter(), Counter(), Counter(), Counter()
    for a in program.atamalar:
        d = bolum.ders(a.ders_id)
        assert a.derslik_id in uygun[d.id]
        dilim = (a.gun, a.saat)
        derslik[(a.derslik_id, *dilim)] += 1
        hoca[(d.hoca_id, *dilim)] += 1
        grup[(d.grup_id, *dilim)] += 1
        ders_dilim[(d.id, *dilim)] += 1
    for c in (derslik, hoca, grup, ders_dilim):
        assert max(c.values()) == 1


def dilimler(bolum: Bolum, program: Program, hedef_turu: str, hedef_id: str):
    if hedef_turu == "hoca":
        idler = {d.id for d in bolum.hoca_dersleri(hedef_id)}
    elif hedef_turu == "grup":
        idler = {d.id for d in bolum.grup_dersleri(hedef_id)}
    else:
        idler = {hedef_id}
    return [a for a in program.atamalar if a.ders_id in idler]


def gunluk_saat(atamalar) -> dict[str, int]:
    return Counter(a.gun for a in atamalar)


def coz_ve_kontrol(bolum, kosullar) -> CozumSonucu:
    s = coz(bolum, kosullar, zaman_siniri_sn=20)
    assert s.durum == "cozuldu"
    temel_kurallari_kontrol(bolum, s.program)
    return s


# --- Testler -------------------------------------------------------------------


def test_kosulsuz_cozulur(bolum):
    s = coz_ve_kontrol(bolum, [])
    # Ornek veride haftalik saat toplami 40 (gorev metnindeki 41 yanlisti)
    assert len(s.program.atamalar) == sum(d.haftalik_saat for d in bolum.dersler) == 40
    assert s.ceza == 0 and s.saglanmayan_tercihler == []


def test_zaman_yasak(bolum):
    s = coz_ve_kontrol(
        bolum, [ZamanYasak(hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"], saatler=None)]
    )
    assert all(a.gun != "Cuma" for a in dilimler(bolum, s.program, "hoca", "H1"))


def test_zaman_yasak_saat_ve_grup(bolum):
    s = coz_ve_kontrol(
        bolum, [ZamanYasak(hedef_turu="grup", hedef_id="G2", gunler=None, saatler=[9, 10])]
    )
    assert all(a.saat not in (9, 10) for a in dilimler(bolum, s.program, "grup", "G2"))


def test_zaman_zorunlu(bolum):
    s = coz_ve_kontrol(
        bolum,
        [ZamanZorunlu(hedef_turu="ders", hedef_id="BMT103", gunler=["Perşembe"], saatler=[13, 14])],
    )
    atamalar = s.program.ders_atamalari("BMT103")
    assert {(a.gun, a.saat) for a in atamalar} == {("Perşembe", 13), ("Perşembe", 14)}


def test_ders_blok(bolum):
    s = coz_ve_kontrol(bolum, [DersBlok(ders_id="BMT301", blok_uzunlugu=2)])
    gunler = defaultdict(list)
    for a in s.program.ders_atamalari("BMT301"):
        gunler[a.gun].append(a.saat)
    for saatler in gunler.values():
        saatler.sort()
        assert len(saatler) == 2 and saatler[1] == saatler[0] + 1


def test_ders_derslik(bolum):
    s = coz_ve_kontrol(bolum, [DersDerslik(ders_id="BMT101", derslik_id="AMFI")])
    assert {a.derslik_id for a in s.program.ders_atamalari("BMT101")} == {"AMFI"}


def test_gunluk_max_saat(bolum):
    s = coz_ve_kontrol(bolum, [GunlukMaxSaat(hedef_turu="grup", hedef_id="G3", max_saat=3)])
    assert max(gunluk_saat(dilimler(bolum, s.program, "grup", "G3")).values()) <= 3


def test_bos_gun(bolum):
    s = coz_ve_kontrol(bolum, [BosGun(hedef_turu="hoca", hedef_id="H2")])
    dolu = gunluk_saat(dilimler(bolum, s.program, "hoca", "H2"))
    assert len([g for g in GUNLER if dolu.get(g, 0) == 0]) >= 1


def test_ayni_gun_olmasin(bolum):
    s = coz_ve_kontrol(bolum, [AyniGunOlmasin(ders_idler=["BMT301", "BMT307"])])
    g1 = {a.gun for a in s.program.ders_atamalari("BMT301")}
    g2 = {a.gun for a in s.program.ders_atamalari("BMT307")}
    assert not (g1 & g2)


def cakisan_kosullar(ucuncu_zorunlu=True, ikinci_zorunlu=True):
    return [
        ZamanYasak(hedef_turu="hoca", hedef_id="H1", gunler=["Salı", "Çarşamba", "Perşembe", "Cuma"], saatler=None),
        GunlukMaxSaat(hedef_turu="hoca", hedef_id="H1", max_saat=3, zorunlu=ikinci_zorunlu, agirlik=7),
        DersDerslik(ders_id="BMT301", derslik_id="AMFI", zorunlu=ucuncu_zorunlu),
    ]


def test_celiski_minimal_kume(bolum):
    s = coz(bolum, cakisan_kosullar(), zaman_siniri_sn=20)
    assert s.durum == "cozumsuz"
    assert s.program is None
    assert s.celisen_kosullar == [0, 1]
    assert not s.temel_kurallar_cozumsuz


def test_celiski_tercih_olunca_cozulur(bolum):
    s = coz(bolum, cakisan_kosullar(ikinci_zorunlu=False), zaman_siniri_sn=20)
    assert s.durum == "cozuldu"
    temel_kurallari_kontrol(bolum, s.program)
    assert s.saglanmayan_tercihler == [1]
    assert s.ceza == 7


def test_zorunlu_ipucu_ayni_tercih_cezasi(bolum):
    # Panelin yolu (zorunlu_ipucu) deneylerin varsayılan yoluyla aynı en iyi tercih cezasını bulur
    a = coz(bolum, cakisan_kosullar(ikinci_zorunlu=False), zaman_siniri_sn=20)
    b = coz(bolum, cakisan_kosullar(ikinci_zorunlu=False), zaman_siniri_sn=20, kalite=True, zorunlu_ipucu=True)
    assert b.durum == "cozuldu"
    temel_kurallari_kontrol(bolum, b.program)
    assert (b.saglanmayan_tercihler, b.ceza) == (a.saglanmayan_tercihler, a.ceza) == ([1], 7)


def test_zorunlu_ipucu_imkansiz_tercihte_program_doner(bolum):
    # 2. sınıfın haftalık saati günde 2 saate sığmaz. Bu koşul tercih olunca varsayılan tek iş
    # parçacıklı arama 30 sn'yi dolduruyordu (zaman_asimi); ipucuyla tercih baştan sağlanamaz sayılır.
    kosullar = [
        GunlukMaxSaat(hedef_turu="grup", hedef_id="G2", max_saat=2, zorunlu=False, agirlik=5),
        ZamanYasak(hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"]),
    ]
    assert coz(bolum, [kosullar[0].model_copy(update={"zorunlu": True})], zaman_siniri_sn=20).durum == "cozumsuz"
    s = coz(bolum, kosullar, zaman_siniri_sn=20, kalite=True, zorunlu_ipucu=True)
    assert s.durum == "cozuldu" and s.saglanmayan_tercihler == [0] and s.ceza == 5
    temel_kurallari_kontrol(bolum, s.program)


def test_zorunlu_ipucu_zorunlular_cozumsuz(bolum):
    # Zorunlular kendi aralarında çelişiyorsa tercih eklemek bir şey değiştirmez: aynı çelişen küme
    kosullar = cakisan_kosullar() + [ZamanYasak(hedef_turu="hoca", hedef_id="H4", gunler=["Cuma"], zorunlu=False)]
    s = coz(bolum, kosullar, zaman_siniri_sn=20, zorunlu_ipucu=True)
    assert s.durum == "cozumsuz" and s.celisen_kosullar == [0, 1]


def test_zorunlular_saglanabilir_mi(bolum):
    assert zorunlular_saglanabilir_mi(bolum, cakisan_kosullar()) is False
    assert zorunlular_saglanabilir_mi(bolum, cakisan_kosullar(ikinci_zorunlu=False)) is True
    assert zorunlular_saglanabilir_mi(bolum, []) is True


def test_temel_kurallar_cozumsuz(bolum):
    # H5 icin tum gunler yasak: lab dersleri yerlestirilemez, ama bu bir kosul; temel kural
    # cozumsuzlugunu gostermek icin lab kapasitesini asan bir bolum kur.
    kucuk = bolum.model_copy(
        update={"derslikler": [r for r in bolum.derslikler if r.tur != "lab"]}
    )
    s = coz(kucuk, [], zaman_siniri_sn=20)
    assert s.durum == "cozumsuz"
    assert s.temel_kurallar_cozumsuz
    assert s.celisen_kosullar == []
