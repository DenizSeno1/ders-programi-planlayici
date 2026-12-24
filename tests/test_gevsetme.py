"""En küçük gevşetme (çözücü) ve ondan yazılan öneriler. LLM yok."""

import json
from itertools import combinations
from pathlib import Path

import pytest

from planlayici.alan import GUNLER, SAATLER, Bolum
from planlayici.cozucu import coz, en_kucuk_gevsetme, zorunlular_saglanabilir_mi
from planlayici.cozucu_onerileri import CozucuOnerisi, cozucu_onerileri, gevsetme_metni, oneri_cumlesi
from planlayici.degerlendirme import uzlasma, yeniden_planlama
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.kosullar import Kosul, kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]
BOLUM = {
    1: Bolum.yukle(KOK / "veriler" / "ornek_bolum.json"),
    2: Bolum.yukle(KOK / "veriler" / "ikinci_bolum.json"),
}

# Ahmet Hoca'nın (H1) haftada 7 saat dersi var
H1 = {"hedef_turu": "hoca", "hedef_id": "H1"}
MAX3 = {"tip": "gunluk_max_saat", **H1, "max_saat": 3}
YALNIZ_PZT_SALI = {"tip": "zaman_zorunlu", **H1, "gunler": ["Pazartesi", "Salı"]}
CAR_PER_CUM_YASAK = {"tip": "zaman_yasak", **H1, "gunler": ["Çarşamba", "Perşembe", "Cuma"]}


def _gevset(liste, i, bolum_no=1):
    kosullar = kosullari_ayristir(liste)
    return kosullar, en_kucuk_gevsetme(BOLUM[bolum_no], kosullar, i)


# --- Koşul tipleri ---------------------------------------------------------------------------------


@pytest.mark.parametrize("liste, i, miktar, yeni", [
    ([YALNIZ_PZT_SALI, MAX3], 1, 1, {"max_saat": 4}),  # 7 saat iki güne: 4 + 3
    ([CAR_PER_CUM_YASAK, MAX3], 0, 3, {"gunler": ["Çarşamba", "Perşembe", "Cuma"]}),  # üç günde birer saat
    ([YALNIZ_PZT_SALI, MAX3], 0, 8, {"saatler": None}),  # bir gün daha
    ([{"tip": "ders_blok", "ders_id": "MAT101", "blok_uzunlugu": 4}, MAX3], 0, 2, {"blok_uzunlugu": 2}),
    ([{"tip": "ayni_gun_olmasin", "ders_idler": ["MAT101", "FIZ101", "BMT101", "BMT103", "MAT201", "BMT201"]}], 0, 1, {}),
], ids=["gunluk_max_saat", "zaman_yasak", "zaman_zorunlu", "ders_blok", "ayni_gun_olmasin"])
def test_en_kucuk_gevsetme(liste, i, miktar, yeni):
    kosullar, g = _gevset(liste, i)
    assert coz(BOLUM[1], kosullar).durum == "cozumsuz"
    assert (g.kosul, g.durum, g.miktar, g.kanitli) == (i, "bulundu", miktar, True)
    eski = kosullar[i]
    assert g.yeni_kosul.tip == eski.tip and g.yeni_kosul.zorunlu and g.yeni_kosul != eski
    assert {a: getattr(g.yeni_kosul, a) for a in yeni} == yeni
    # Koşulun yeni haliyle, öbürleri aynen kalırken program gerçekten kurulur
    kosullar[i] = g.yeni_kosul
    c = coz(BOLUM[1], kosullar)
    assert c.durum == "cozuldu"
    rapor = denetle(BOLUM[1], c.program, kosullar)
    assert rapor.gecerli and rapor.zorunlu_uyum_orani == 1


def test_eklenen_gun_ve_listeden_cikan_ders():
    kosullar, g = _gevset([YALNIZ_PZT_SALI, MAX3], 0)
    assert set(g.yeni_kosul.gunler) > {"Pazartesi", "Salı"} and len(g.yeni_kosul.gunler) == 3
    liste = ["MAT101", "FIZ101", "BMT101", "BMT103", "MAT201", "BMT201"]
    _, g = _gevset([{"tip": "ayni_gun_olmasin", "ders_idler": liste}], 0)
    assert set(g.yeni_kosul.ders_idler) < set(liste) and len(g.yeni_kosul.ders_idler) == 5


def test_serbest_kalan_saatler_bitisik():
    """Eşit küçüklükte gevşetmelerden saatleri dağınık olan seçilmez: 7 saat, her gün en çok 3; cuma da kapalı."""
    kosullar, g = _gevset([
        {"tip": "zaman_yasak", **H1, "gunler": ["Salı", "Çarşamba", "Perşembe", "Cuma"]}, MAX3,
        {"tip": "zaman_yasak", **H1, "gunler": ["Cuma"]},
    ], 0)
    assert g.miktar == 8 and g.kanitli  # dört günde ikişer saat: cumanınki işe yaramaz ama biçim ayıramıyor
    serbest = sorted(set(SAATLER) - set(g.yeni_kosul.saatler))
    assert serbest in ([9, 10], [15, 16])
    assert " ve 1" not in gevsetme_metni(kosullar[0], g.yeni_kosul, BOLUM[1]).split("günleri")[1]


def test_derslik_gevsetmesi():
    """İki ders aynı saatte aynı dersliğe zorlanmış: biri uygun başka bir dersliğe geçer."""
    saat = {"tip": "zaman_zorunlu", "hedef_turu": "ders", "gunler": ["Pazartesi"], "saatler": [9, 10, 11]}
    kosullar, g = _gevset([
        {"tip": "ders_derslik", "ders_id": "BMT303", "derslik_id": "D101"},
        {"tip": "ders_derslik", "ders_id": "BMT101", "derslik_id": "D101"},
        {**saat, "hedef_id": "BMT303"}, {**saat, "hedef_id": "BMT101"},
    ], 0)
    assert g.durum == "bulundu" and g.kanitli and g.yeni_kosul.derslik_id == "D102"  # kapasitesi en yakın olan
    assert gevsetme_metni(kosullar[0], g.yeni_kosul, BOLUM[1]) == "derslik D-101 yerine D-102 olsun"


@pytest.mark.parametrize("liste, i, durum", [
    # Tek güne 7 saat gerekir: "günde en çok 7", 7 saatlik hocayı kısıtlamaz, yani gevşetme sayılmaz
    ([{**YALNIZ_PZT_SALI, "gunler": ["Pazartesi"]}, MAX3], 1, "yetmiyor"),
    ([{"tip": "bos_gun", **H1}, MAX3], 0, "gevsetilemez"),
    ([{"tip": "ayni_gun_olmasin", "ders_idler": ["MAT101", "FIZ101"]}, MAX3], 0, "gevsetilemez"),
    ([{**MAX3, "max_saat": 6}], 0, "gevsetilemez"),
    ([{"tip": "ders_blok", "ders_id": "BMT101", "blok_uzunlugu": 3}], 0, "gevsetilemez"),  # 3 saatin başka bloğu yok
], ids=["yetmiyor", "bos_gun", "iki_ders", "kisitlamayan_sinir", "tek_blok"])
def test_gevsetme_bulunamayan_kosul(liste, i, durum):
    _, g = _gevset(liste, i)
    assert (g.durum, g.yeni_kosul, g.kanitli) == (durum, None, False)


def test_gevsetme_belirli_ve_tekrarlanir():
    ilk = _gevset([CAR_PER_CUM_YASAK, MAX3], 0)[1]
    assert _gevset([CAR_PER_CUM_YASAK, MAX3], 0)[1] == ilk


# --- Gerçekten en küçük mü? -------------------------------------------------------------------------


def _altkumeler(kume) -> list[set]:
    return [set(c) for n in range(1, len(kume) + 1) for c in combinations(sorted(kume), n)]


def _daha_kucukler(k: Kosul, miktar: int) -> list[Kosul]:
    """Koşulun, `miktar`dan küçük bütün gevşetmeleri (gevsetme.py'den bağımsız listelenir)."""
    if k.tip == "gunluk_max_saat":
        return [k.model_copy(update={"max_saat": n}) for n in range(k.max_saat + 1, k.max_saat + miktar)]
    if k.tip not in ("zaman_yasak", "zaman_zorunlu"):
        return []
    gunler, saatler = set(k.gunler or GUNLER), set(k.saatler or SAATLER)
    sonuc = []
    for g in _altkumeler(GUNLER):
        for s in _altkumeler(SAATLER):
            gevsek = (g <= gunler and s <= saatler) if k.tip == "zaman_yasak" else (g >= gunler and s >= saatler)
            fark = abs(len(gunler) * len(saatler) - len(g) * len(s))
            if gevsek and 0 < fark < miktar and len(g) * len(s) < len(GUNLER) * len(SAATLER):
                sonuc.append(k.model_copy(update={"gunler": [x for x in GUNLER if x in g], "saatler": sorted(s)}))
    return sonuc


def _senaryo(kimlik: str) -> tuple[Bolum, list[Kosul]]:
    for ad, no in (("senaryolar.json", 1), ("ikinci_bolum/senaryolar.json", 2)):
        for s in json.loads((KOK / "deneyler" / ad).read_text(encoding="utf-8")):
            if s["id"] == kimlik:
                return BOLUM[no], kosullari_ayristir(s["beklenen_kosullar"])
    raise KeyError(kimlik)


@pytest.mark.parametrize("kimlik", ["S2", "S3", "ES1", "ES2"])
def test_daha_kucuk_hicbir_gevsetme_yetmez(kimlik):
    bolum, kosullar = _senaryo(kimlik)
    bulunan = 0
    for i in coz(bolum, kosullar).celisen_kosullar:
        g = en_kucuk_gevsetme(bolum, kosullar, i)
        if g.durum != "bulundu":
            continue
        bulunan += 1
        assert g.kanitli
        for aday in _daha_kucukler(kosullar[i], g.miktar):
            deneme = list(kosullar)
            deneme[i] = aday
            assert zorunlular_saglanabilir_mi(bolum, deneme) is False, (kimlik, i, g, aday)
    assert bulunan


# --- Öneriler ve metinleri ---------------------------------------------------------------------------


def test_cozucu_onerileri_celisen_her_kosul_icin():
    bolum, kosullar = _senaryo("S4")
    celisen = coz(bolum, kosullar).celisen_kosullar
    oneriler = cozucu_onerileri(bolum, kosullar, celisen)
    assert [o.kosul for o in oneriler] == celisen and all(o.durum == "cozuyor" and o.kanitli for o in oneriler)
    for o in oneriler:
        assert not o.metin[0].islower() and not o.metin.endswith(".") and oneri_cumlesi(o) == o.metin + "."
        assert o.sozluk()["yeni_kosul"]["tip"] == kosullar[o.kosul].tip
        deneme = list(kosullar)
        deneme[o.kosul] = o.yeni_kosul
        assert coz(bolum, deneme).durum == "cozuldu"


def test_gevsemeyen_ve_baska_celiskisi_olan_kosullar():
    kosullar = kosullari_ayristir([{**YALNIZ_PZT_SALI, "gunler": ["Pazartesi"]}, MAX3])
    gun, sinir = cozucu_onerileri(BOLUM[1], kosullar, [0, 1])
    assert gun.durum == "cozuyor" and gun.metin.endswith("günleri de ders olabilsin")
    assert sinir.durum == "gevsemez" and oneri_cumlesi(sinir) == (
        "Bu koşulu gevşetmek yetmiyor; kapatmak ya da tercihe çevirmek gerekir.")
    (o,) = cozucu_onerileri(BOLUM[1], kosullari_ayristir([{"tip": "bos_gun", **H1}]), [0])
    assert o.durum == "gevsemez" and "daha gevşek bir hali yok" in o.metin

    # Birbirinden bağımsız iki çelişki: birini gevşetmek programı kurmaz, yalnızca o çelişkiyi giderir
    kosullar = kosullari_ayristir([
        YALNIZ_PZT_SALI, MAX3,
        {"tip": "zaman_zorunlu", "hedef_turu": "hoca", "hedef_id": "H2", "gunler": ["Salı", "Çarşamba"]},
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H2", "max_saat": 3},
    ])
    celisen = coz(BOLUM[1], kosullar).celisen_kosullar
    oneriler = cozucu_onerileri(BOLUM[1], kosullar, celisen)
    assert len(oneriler) == 2 and all(o.durum == "kismi" for o in oneriler)
    assert oneri_cumlesi(oneriler[1]).endswith("ama koşullarda başka bir çelişki daha var.")
    for o in oneriler:
        deneme = list(kosullar)
        deneme[o.kosul] = o.yeni_kosul
        assert coz(BOLUM[1], deneme).celisen_kosullar == [i for i in range(4) if i not in celisen]


def test_kanitlanmamis_gevsetme_en_kucuk_diye_sunulmaz():
    yeni = kosullari_ayristir([{**MAX3, "max_saat": 5}])[0]
    o = CozucuOnerisi(0, "cozuyor", "Günlük sınır 3 yerine 5 saat olsun", yeni, 2, kanitli=False)
    assert "kanıtlanamadı" in oneri_cumlesi(o) and "kanıtlanamadı" not in o.metin


@pytest.mark.parametrize("eski, yeni, metin", [
    (_e := {"tip": "zaman_yasak", **H1, "gunler": ["Perşembe", "Cuma"], "saatler": None}, {"gunler": ["Cuma"]},
     "Perşembe günü ders olabilsin"),
    (_e, {"saatler": [9, 10, 11, 12]}, "Perşembe ve Cuma günleri 13:00–17:00 arasında ders olabilsin"),
    (_e, {"gunler": ["Cuma"], "saatler": [9, 10]}, "yasak yalnızca Cuma günü 09:00–11:00 arasında kalsın"),
    ({**_e, "gunler": None, "saatler": [9, 10, 16]}, {"saatler": [9, 10]},
     "her gün 16:00–17:00 arasında ders olabilsin"),
    ({**_e, "tip": "zaman_zorunlu"}, {"gunler": ["Salı", "Perşembe", "Cuma"]}, "Salı günü de ders olabilsin"),
    ({**_e, "tip": "zaman_zorunlu", "saatler": [9, 10]}, {"saatler": [9, 10, 11]},
     "Perşembe ve Cuma günleri 11:00–12:00 arasında da ders olabilsin"),
    ({**_e, "tip": "zaman_zorunlu", "saatler": [9, 10]}, {"gunler": None, "saatler": [9, 10, 11]},
     "dersler 09:00–12:00 arasında olabilsin"),
    (MAX3, {"max_saat": 4}, "günlük sınır 3 yerine 4 saat olsun"),
    ({"tip": "ders_blok", "ders_id": "MAT101", "blok_uzunlugu": 4}, {"blok_uzunlugu": 2},
     "4 saatlik yerine 2 saatlik bloklar olsun"),
    ({"tip": "ayni_gun_olmasin", "ders_idler": ["MAT101", "FIZ101", "BMT101"]}, {"ders_idler": ["MAT101", "BMT101"]},
     "FIZ101 listeden çıksın; MAT101 ve BMT101 yine ayrı günlerde olsun"),
])
def test_gevsetme_metni(eski, yeni, metin):
    k = kosullari_ayristir([eski])[0]
    assert gevsetme_metni(k, k.model_copy(update=yeni), BOLUM[1]) == metin


def test_gevsetme_olcumu(monkeypatch, tmp_path):
    """--gevsetme tablosu; hızlı olsun diye yalnızca ikinci bölümün üç senaryosuyla."""
    ikinci = tuple(x for x in uzlasma.SETLER["test"] if x[1] == 2)
    monkeypatch.setattr(uzlasma, "SETLER", {"test": ikinci})
    dosya = tmp_path / "g.md"
    yeniden_planlama.main(["--gevsetme", "--cikti", str(dosya)])
    metin = dosya.read_text(encoding="utf-8")
    assert "| ES1 |" in metin and "3 senaryoda çelişen" in metin and "3/3" in metin and "| kanıtlandı |" in metin
