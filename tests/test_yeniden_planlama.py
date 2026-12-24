"""Önceki programı koruyarak yeniden planlama: çözücü aşaması, değişim sayımı, komut satırı ve ölçüm komutu."""

import json
from itertools import combinations
from pathlib import Path

import pytest
from ortools.sat.python import cp_model

from planlayici.alan import GUNLER, Bolum, Program
from planlayici.cozucu import coz
from planlayici.cozucu.cpsat import _kur
from planlayici.degerlendirme import yeniden_planlama
from planlayici.degerlendirme.degisim import degisim_satirlari, program_degisimi
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.degerlendirme.kalite import program_kalitesi
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]
VERI = {1: KOK / "veriler" / "ornek_bolum.json", 2: KOK / "veriler" / "ikinci_bolum.json"}


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(VERI[1])


@pytest.fixture(scope="module")
def ilk(bolum) -> Program:
    """Koşulsuz, kalite aşamasından geçmiş program."""
    return coz(bolum, [], kalite=True).program


def _yasak(hoca, gunler=None, saatler=None, **k) -> dict:
    return {"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": hoca, "gunler": gunler, "saatler": saatler, **k}


SAYILAR = ("saati_degisen_ders", "dersligi_degisen_ders", "tasinan_saat", "dersligi_degisen_saat")


def _sayilar(cozum) -> tuple:
    return tuple(getattr(cozum, a) for a in SAYILAR)


def _denetle(bolum, kosullar, cozum, onceki) -> dict:
    """Program geçerli mi, çözücünün bildirdiği sayılar programdan yeniden sayılanlarla aynı mı?"""
    rapor = denetle(bolum, cozum.program, kosullar)
    assert rapor.gecerli and rapor.zorunlu_uyum_orani == 1
    d = program_degisimi(bolum, onceki, cozum.program)
    assert _sayilar(cozum) == tuple(d[a] for a in SAYILAR)
    return d


# --- Çözücü ----------------------------------------------------------------------------------------


def test_onceki_verilmezse_degisim_yok(bolum, ilk):
    c = coz(bolum, [])
    assert _sayilar(c) == (None,) * 4 and not c.degisim_kanitli and c.degisim_sure_sn == 0


@pytest.mark.parametrize("kalite", [False, True])
def test_yeni_kosulu_saglayan_program_aynen_kalir(bolum, ilk, kalite):
    # Ahmet Hoca'nın zaten dersi olmayan günü yasaklanıyor
    dolu = {a.gun for a in ilk.atamalar if bolum.ders(a.ders_id).hoca_id == "H1"}
    bos = next(g for g in GUNLER if g not in dolu)
    kosullar = kosullari_ayristir([_yasak("H1", [bos])])
    c = coz(bolum, kosullar, kalite=kalite, onceki=ilk)
    assert set(c.program.atamalar) == set(ilk.atamalar)
    assert _sayilar(c) == (0, 0, 0, 0) and c.degisim_kanitli
    assert c.kalite_cezasi == (program_kalitesi(bolum, ilk)["kalite_cezasi"] if kalite else None)
    assert c.kalite_sure_sn == 0  # değişmeyen programda kalite aşaması çalışmaz


VAKALAR = {
    # Son koşul sonradan gelir; sayılar SAYILAR'ın sırasıyla
    "iki ders": (1, (2, 0, 2, 0), [
        _yasak("H3", ["Pazartesi", "Salı", "Çarşamba"]),
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H4", "max_saat": 3},
        _yasak("H4", ["Salı"], [13, 14, 15, 16]),
        {"tip": "zaman_yasak", "hedef_turu": "grup", "hedef_id": "G3", "gunler": ["Pazartesi"], "saatler": [9, 10, 11, 12]},
    ]),
    "üç ders": (1, (3, 0, 3, 0), [
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H4", "max_saat": 3},
        _yasak("H2", ["Çarşamba"], [13, 14, 15, 16]),
        _yasak("H5", ["Pazartesi"]),
        {"tip": "zaman_yasak", "hedef_turu": "grup", "hedef_id": "G2", "gunler": ["Perşembe"]},
    ]),
    "ikinci bölüm": (2, (2, 1, 3, 3), [
        {"tip": "ayni_gun_olmasin", "ders_idler": ["EEM105", "EEM405"]},
        _yasak("EH1", ["Perşembe"]),
        {"tip": "ders_derslik", "ders_id": "MAT111", "derslik_id": "Z10"},
        _yasak("EH7", ["Pazartesi"]),
    ]),
}


# Vakaların önceki programları, ilk üç koşulla. Çözücüye kurdurulmaz: başka bir işletim sisteminde eşit
# iyilikte başka bir program bulabiliyor, ondan en az değişiklik de başka çıkıyor.
ONCEKILER = {
    "iki ders": """
        BMT101: Perşembe 12 D101, Cuma 9 AMFI, Cuma 11 D101
        BMT103: Pazartesi 10 LAB1, Salı 14 LAB1
        MAT101: Pazartesi 14 D101, Salı 10 D101, Çarşamba 12 D101, Çarşamba 13 D101
        FIZ101: Salı 13 D101, Perşembe 14 AMFI, Cuma 16 D101
        BMT105: Pazartesi 16 D101, Çarşamba 14 D101
        BMT201: Perşembe 14 D101, Cuma 12 AMFI, Cuma 13 D101
        BMT203: Pazartesi 11 LAB1, Pazartesi 14 LAB1
        MAT201: Salı 9 AMFI, Çarşamba 10 D101, Cuma 15 AMFI
        BMT205: Pazartesi 13 AMFI, Perşembe 10 D101, Cuma 9 D101
        BMT207: Pazartesi 15 D101, Çarşamba 16 D101, Perşembe 16 D101
        BMT301: Pazartesi 12 D101, Pazartesi 13 D101, Salı 9 D101, Cuma 15 D101
        BMT303: Perşembe 11 D101, Cuma 12 D101, Cuma 14 D101
        BMT305: Salı 10 LAB1, Çarşamba 10 LAB1
        BMT307: Pazartesi 10 D101, Salı 12 D101, Cuma 10 D101
    """,
    "üç ders": """
        BMT101: Çarşamba 11 D101, Çarşamba 13 D101, Cuma 9 D101
        BMT103: Salı 10 LAB1, Çarşamba 12 LAB1
        MAT101: Pazartesi 12 D101, Pazartesi 13 D101, Çarşamba 15 D101, Cuma 15 AMFI
        FIZ101: Perşembe 15 D101, Cuma 12 AMFI, Cuma 16 AMFI
        BMT105: Pazartesi 11 D101, Salı 9 AMFI
        BMT201: Cuma 10 AMFI, Cuma 11 AMFI, Cuma 13 D101
        BMT203: Çarşamba 10 LAB1, Perşembe 10 LAB1
        MAT201: Salı 13 D101, Perşembe 14 D101, Cuma 16 D101
        BMT205: Perşembe 13 D101, Cuma 12 D101, Cuma 15 D101
        BMT207: Pazartesi 15 AMFI, Salı 9 D101, Çarşamba 16 D101
        BMT301: Pazartesi 14 D101, Pazartesi 15 D101, Perşembe 9 D101, Cuma 11 D101
        BMT303: Pazartesi 10 D101, Salı 12 D101, Cuma 10 D101
        BMT305: Salı 11 LAB1, Salı 13 LAB1
        BMT307: Salı 14 D101, Çarşamba 10 D101, Perşembe 10 D101
    """,
    "ikinci bölüm": """
        EEM101: Pazartesi 13 Z10, Salı 15 Z10
        MAT111: Pazartesi 14 Z10, Pazartesi 16 Z10, Salı 9 Z10, Çarşamba 13 Z10
        FIZ111: Pazartesi 10 Z10, Salı 10 Z10, Çarşamba 11 Z10
        EEM103: Çarşamba 9 Z10, Perşembe 12 Z10
        EEM105: Pazartesi 11 ELAB, Pazartesi 15 ELAB
        EEM201: Pazartesi 11 Z10, Çarşamba 15 Z10, Perşembe 11 Z10, Perşembe 13 Z10
        EEM203: Salı 10 ELAB, Salı 13 ELAB
        MAT211: Pazartesi 9 Z10, Cuma 11 Z10, Cuma 16 Z10
        EEM205: Çarşamba 12 Z10, Perşembe 14 Z10, Cuma 9 Z10
        EEM301: Salı 12 Z10, Salı 13 Z10, Çarşamba 14 Z11
        EEM303: Pazartesi 9 ELAB, Pazartesi 16 ELAB
        EEM305: Perşembe 9 Z11, Perşembe 10 Z10, Cuma 12 Z11
        EEM307: Salı 16 Z10, Cuma 13 Z10, Cuma 14 Z10
        EEM309: Çarşamba 10 Z10, Perşembe 16 Z10, Cuma 10 Z10
        EEM401: Salı 11 Z10, Çarşamba 16 Z10, Perşembe 15 Z10
        EEM403: Salı 14 Z10, Çarşamba 14 Z10, Cuma 15 Z10
        EEM405: Perşembe 13 ELAB, Cuma 11 ELAB
        EEM407: Pazartesi 12 Z10, Perşembe 9 Z10, Cuma 12 Z10
    """,
}


def _oku(metin: str) -> Program:
    """Satır başına bir ders: "BMT103: Pazartesi 10 LAB1, Salı 14 LAB1" """
    satirlar = [s.strip().split(": ") for s in metin.strip().splitlines()]
    return Program.model_validate({"atamalar": [
        {"ders_id": ders, "gun": gun, "saat": int(saat), "derslik_id": derslik}
        for ders, yerler in satirlar for gun, saat, derslik in (y.split() for y in yerler.split(", "))
    ]})


def _zorunlu_model(bolum, kosullar):
    k = _kur(bolum, kosullar, list(range(len(kosullar))))
    for e in k.e.values():
        k.model.add(e == 1)
    return k


def _coz(k) -> int:
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    return solver.solve(k.model)


def _yalniz_bunlar_oynarsa(bolum, kosullar, onceki, serbest) -> int:
    """Seçilen dersler dışındakilerin saatleri sabitken program var mı? (değişim aşamasını kullanmaz)"""
    k = _zorunlu_model(bolum, kosullar)
    for a in onceki.atamalar:
        if a.ders_id not in serbest:
            k.model.add(k.y[(a.ders_id, GUNLER.index(a.gun), a.saat)] == 1)
    return _coz(k)


def _derslik_saati_azalirsa(bolum, kosullar, onceki, sayilar) -> int:
    """İlk üç sayı aşılmadan dersliği değişen saat bir eksik olabilir mi? (değişim aşamasını kullanmaz)"""
    k = _zorunlu_model(bolum, kosullar)
    yer = {(a.ders_id, GUNLER.index(a.gun), a.saat): a.derslik_id for a in onceki.atamalar}
    derslikler = {d.id: {a.derslik_id for a in onceki.ders_atamalari(d.id)} for d in bolum.dersler}
    saati, dersligi = ({d: k.model.new_bool_var("") for d in derslikler} for _ in range(2))
    for dilim, r in yer.items():
        k.model.add(k.y[dilim] == 1).only_enforce_if(~saati[dilim[0]])
        k.model.add(k.x[(*dilim, r)] == 1).only_enforce_if(~saati[dilim[0]], ~dersligi[dilim[0]])
    baska = [x for (*dilim, r), x in k.x.items() if r not in (yer.get(tuple(dilim)) or derslikler[dilim[0]])]
    for toplam, sinir in zip(
        (sum(saati.values()), sum(dersligi.values()), sum(1 - k.y[dilim] for dilim in yer), sum(baska)),
        (*sayilar[:3], sayilar[3] - 1),
    ):
        k.model.add(toplam <= sinir)
    return _coz(k)


@pytest.mark.parametrize("ad", VAKALAR)
def test_en_az_ders_degisir(ad):
    """Kanıt bağımsız sınanır: daha az dersi oynatan her seçim tek tek denenir, hiçbiri program vermez."""
    no, beklenen, liste = VAKALAR[ad]
    b, kosullar, onceki = Bolum.yukle(VERI[no]), kosullari_ayristir(liste), _oku(ONCEKILER[ad])
    rapor = denetle(b, onceki, kosullar)
    assert rapor.gecerli and rapor.kosul_sonuclari == [True, True, True, False]
    c = coz(b, kosullar, onceki=onceki)
    d = _denetle(b, kosullar, c, onceki)
    assert _sayilar(c) == beklenen and c.degisim_kanitli
    degisen = {x["ders_id"] for x in d["dersler"] if x["tur"] == "saat"}
    assert _yalniz_bunlar_oynarsa(b, kosullar, onceki, degisen) == cp_model.OPTIMAL
    for az in combinations([x.id for x in b.dersler], beklenen[0] - 1):
        assert _yalniz_bunlar_oynarsa(b, kosullar, onceki, set(az)) == cp_model.INFEASIBLE, az
    assert _derslik_saati_azalirsa(b, kosullar, onceki, beklenen) == cp_model.INFEASIBLE
    assert _derslik_saati_azalirsa(b, kosullar, onceki, (*beklenen[:3], beklenen[3] + 1)) == cp_model.OPTIMAL


def test_bastan_kurmaktan_az_degisir_ve_ayni_sonucu_verir(bolum, ilk):
    """Mehmet Hoca'nın bir dersi varken o günü kapatmak: kalite aşaması da açık."""
    gun = next(a.gun for a in ilk.atamalar if bolum.ders(a.ders_id).hoca_id == "H3")
    kosullar = kosullari_ayristir([_yasak("H3", [gun])])
    korunan, bastan = coz(bolum, kosullar, kalite=True, onceki=ilk), coz(bolum, kosullar, kalite=True)
    _denetle(bolum, kosullar, korunan, ilk)
    assert 1 <= korunan.saati_degisen_ders < program_degisimi(bolum, ilk, bastan.program)["saati_degisen_ders"]
    assert korunan.ceza == bastan.ceza == 0
    assert korunan.kalite_cezasi == program_kalitesi(bolum, korunan.program)["kalite_cezasi"]
    # Aynı girdi aynı programı verir
    assert coz(bolum, kosullar, kalite=True, onceki=ilk).program == korunan.program


def test_tercih_korumadan_once_gelir(bolum, ilk):
    """Sağlanabilen bir tercih, önceki program bozulmasın diye feda edilmez."""
    gun = next(a.gun for a in ilk.atamalar if bolum.ders(a.ders_id).hoca_id == "H3")
    kosullar = kosullari_ayristir([_yasak("H3", [gun], zorunlu=False, agirlik=1)])
    assert denetle(bolum, ilk, kosullar).kosul_sonuclari == [False]
    c = coz(bolum, kosullar, onceki=ilk)
    assert c.ceza == 0 and c.saglanmayan_tercihler == [] and c.saati_degisen_ders >= 1


def test_yalnizca_dersligi_degisen_ders(bolum, ilk):
    """Dersin kendi saatlerinde boş olan bir dersliğe alınması yeter: saatler yerinde kalır."""
    dolu = {(a.derslik_id, a.gun, a.saat) for a in ilk.atamalar}
    ders, derslik = next(
        (d.id, r.id)
        for d in bolum.dersler
        for r in bolum.uygun_derslikler(d)
        if all((r.id, a.gun, a.saat) not in dolu for a in ilk.ders_atamalari(d.id))
    )
    kosullar = kosullari_ayristir([{"tip": "ders_derslik", "ders_id": ders, "derslik_id": derslik}])
    c = coz(bolum, kosullar, kalite=True, onceki=ilk)
    d = _denetle(bolum, kosullar, c, ilk)
    assert _sayilar(c) == (0, 1, 0, bolum.ders(ders).haftalik_saat) and [(x["ders_id"], x["tur"]) for x in d["dersler"]] == [(ders, "derslik")]


def test_cozumsuzde_sonuc_ayni(bolum, ilk):
    kosullar = kosullari_ayristir([
        {"tip": "zaman_zorunlu", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Pazartesi", "Salı"]},
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H1", "max_saat": 3},
    ])
    c, bastan = coz(bolum, kosullar, onceki=ilk), coz(bolum, kosullar)
    assert c.durum == bastan.durum == "cozumsuz" and c.celisen_kosullar == bastan.celisen_kosullar == [0, 1]
    assert _sayilar(c) == (None,) * 4


def test_sure_yetmezse_ilk_program_kalir(bolum, ilk, monkeypatch):
    """Ara aşama süre sınırında bir şey bulamazsa program yine geçerlidir; değişim dürüstçe bildirilir."""
    monkeypatch.setattr("planlayici.cozucu.cpsat._degisimi_azalt", lambda *a, **k: None)
    c = coz(bolum, [], kalite=True, onceki=ilk)
    _denetle(bolum, [], c, ilk)
    assert not c.degisim_kanitli and c.program is not None


def test_bos_onceki_program(bolum):
    c = coz(bolum, [], kalite=True, onceki=Program(atamalar=[]))
    assert c.durum == "cozuldu" and _sayilar(c) == (0, 0, 0, 0)
    assert denetle(bolum, c.program, []).gecerli


def test_bolum_verisi_degisirse(bolum, ilk):
    """Yeni ders eklenir, bir derslik kapanır, bir dersin saati azalır: kalan program yine korunur."""
    veri = bolum.model_dump()
    yeni_ders = {"id": "BMT399", "ad": "Seminer", "hoca_id": "H4", "grup_id": "G3", "haftalik_saat": 1}
    b = Bolum.model_validate(veri | {"dersler": [*veri["dersler"], yeni_ders]})
    c = coz(b, [], onceki=ilk)
    assert _denetle(b, [], c, ilk)["toplam_ders"] == 15
    assert _sayilar(c) == (0, 0, 0, 0) and set(ilk.atamalar) < set(c.program.atamalar)

    kapanan = "D102"
    onceki = coz(bolum, kosullari_ayristir([{"tip": "ders_derslik", "ders_id": "BMT303", "derslik_id": kapanan}])).program
    orada = {a.ders_id for a in onceki.atamalar if a.derslik_id == kapanan}
    b = Bolum.model_validate(veri | {"derslikler": [r for r in veri["derslikler"] if r["id"] != kapanan]})
    c = coz(b, [], onceki=onceki)
    d = _denetle(b, [], c, onceki)
    assert orada <= {x["ders_id"] for x in d["dersler"]} and c.degisim_kanitli
    # Kapanan dersliğin adı artık bölümde yok; kimliği yazılır
    assert any(kapanan in s for s in degisim_satirlari(b, d)) or all(x["tur"] == "saat" for x in d["dersler"])

    azalan = [{**d, "haftalik_saat": 3} if d["id"] == "MAT101" else d for d in veri["dersler"]]
    b = Bolum.model_validate(veri | {"dersler": azalan})
    for tohum in range(3):  # arama başka yoldan gitse de kalan üç saatin dersliği değişmez
        c = coz(b, [], onceki=ilk, tohum=tohum)
        d = _denetle(b, [], c, ilk)
        assert _sayilar(c) == (1, 0, 1, 0) and degisim_satirlari(b, d)[0].endswith("kalktı")

    # Bölümden kaldırılan dersin eski yeri değişim sayılmaz
    b = Bolum.model_validate(veri | {"dersler": [d for d in veri["dersler"] if d["id"] != "MAT101"]})
    c = coz(b, [], onceki=ilk)
    _denetle(b, [], c, ilk)
    assert _sayilar(c) == (0, 0, 0, 0)


# --- Değişim sayımı ----------------------------------------------------------------------------------


def _program(*yerler) -> Program:
    """("BMT301", "Cuma", "D101", 9, 10, 11) → üç saatlik atama"""
    return Program.model_validate({"atamalar": [
        {"ders_id": d, "gun": g, "saat": s, "derslik_id": r} for d, g, r, *saatler in yerler for s in saatler
    ]})


def test_program_degisimi_ve_satirlari(bolum):
    onceki = _program(
        ("BMT301", "Cuma", "D101", 9, 10, 11, 12), ("BMT303", "Salı", "D101", 9, 10, 11),
        ("BMT307", "Çarşamba", "D102", 13, 14, 15), ("MAT101", "Pazartesi", "AMFI", 9, 10, 11, 12),
    )
    yeni = _program(
        ("BMT301", "Cuma", "D101", 9, 10), ("BMT301", "Perşembe", "D101", 15, 16),  # 2 saati taşındı
        ("BMT303", "Salı", "D102", 9, 10, 11),  # yalnızca derslik
        ("BMT307", "Pazartesi", "AMFI", 13, 15, 16),  # hem saat hem derslik; saatler ayrı
        ("MAT101", "Pazartesi", "AMFI", 9, 10, 11, 12), ("FIZ101", "Salı", "AMFI", 9),  # aynı; eskide yok
    )
    d = program_degisimi(bolum, onceki, yeni)
    assert tuple(d[a] for a in SAYILAR) == (2, 1, 5, 6)  # BMT303 ve BMT307'nin üçer saati başka derslikte
    assert (d["toplam_ders"], d["toplam_saat"]) == (14, 40)
    assert [(x["ders_id"], x["tur"], x["tasinan_saat"]) for x in d["dersler"]] == [
        ("BMT301", "saat", 2), ("BMT303", "derslik", 0), ("BMT307", "saat", 3)]
    assert d["dersler"][0]["eski"] == [  # yerinde kalan 9 ve 10 yazılmaz
        {"gun": "Cuma", "saat": 11, "derslik_id": "D101"}, {"gun": "Cuma", "saat": 12, "derslik_id": "D101"}]
    assert degisim_satirlari(bolum, d) == [
        f"BMT301 {bolum.ders('BMT301').ad}: Cuma 11:00–13:00 → Perşembe 15:00–17:00",
        f"BMT303 {bolum.ders('BMT303').ad}: D-101 → D-102 (Salı 09:00–12:00)",
        f"BMT307 {bolum.ders('BMT307').ad}: Çarşamba 13:00–16:00 → Pazartesi 13:00–14:00, Pazartesi 15:00–17:00, Amfi",
    ]
    assert program_degisimi(bolum, onceki, onceki)["dersler"] == []


# --- Komut satırı ------------------------------------------------------------------------------------


def _komut(monkeypatch, capsys, *argv) -> str:
    from planlayici.__main__ import main

    monkeypatch.setattr("sys.argv", ["planlayici", *map(str, argv)])
    main()
    return capsys.readouterr().out


def test_komut_satiri_kaydet_ve_onceki(tmp_path, monkeypatch, capsys):
    k1, k2, p = tmp_path / "k1.json", tmp_path / "k2.json", tmp_path / "yeni klasör" / "p.json"
    k1.write_text(json.dumps([_yasak("H1", ["Cuma"])]), encoding="utf-8-sig")  # PowerShell'in yazdığı gibi, BOM'lu
    _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", k1, "--kaydet", p)
    onceki = Program.model_validate_json(p.read_text(encoding="utf-8"))
    assert len(onceki.atamalar) == 40

    cikti = _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", k1, "--onceki", p)
    assert "Önceki programa göre 0/14 dersin yeri değişti." in cikti

    gun = next(a.gun for a in onceki.atamalar if a.ders_id == "MAT101")
    k2.write_text(json.dumps([_yasak("H1", ["Cuma"]), _yasak("H1", [gun])]), encoding="utf-8")
    cikti = _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", k2, "--onceki", p)
    assert "/14 dersin yeri değişti:" in cikti and "  - MAT101 Matematik I: " in cikti


def test_komut_satiri_hatalari_ve_gevsetme(tmp_path, monkeypatch, capsys, bolum, ilk):
    kosullar, p = tmp_path / "k.json", tmp_path / "p.json"
    kosullar.write_text(json.dumps([
        {"tip": "zaman_zorunlu", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Pazartesi", "Salı"]},
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H1", "max_saat": 3},
    ]), encoding="utf-8")
    cikti = _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", kosullar)
    assert "Çelişen koşullar: [0, 1]" in cikti and "  [1] Günlük sınır 3 yerine 4 saat olsun." in cikti

    p.write_text(ilk.model_dump_json(), encoding="utf-8")
    with pytest.raises(SystemExit, match="bu bölümün programı değil"):  # --veri unutuldu
        _komut(monkeypatch, capsys, "--veri", VERI[2], "--kosullar", kosullar, "--onceki", p)
    p.write_text('{"atamalar": [{"ders_id": "MAT101"}]}', encoding="utf-8")
    with pytest.raises(SystemExit, match=r"önceki program geçersiz: .*atamalar\.0\.gun: eksik"):
        _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", kosullar, "--onceki", p)
    with pytest.raises(SystemExit, match="önceki program okunamadı: .*dosya yok"):
        _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", kosullar, "--onceki", tmp_path / "yok.json")
    with pytest.raises(SystemExit, match="bölüm verisi okunamadı: .*dosya yok"):
        _komut(monkeypatch, capsys, "--veri", tmp_path / "yok.json", "--kosullar", kosullar)
    with pytest.raises(SystemExit, match="bölüm verisi geçersiz: .*ad: eksik"):  # dosyalar karıştı
        _komut(monkeypatch, capsys, "--veri", "veriler/ornek_kosullar.json", "--kosullar", kosullar)

    def kosul_hatasi(icerik: bytes) -> str:
        kosullar.write_bytes(icerik)
        with pytest.raises(SystemExit) as e:
            _komut(monkeypatch, capsys, "--veri", VERI[1], "--kosullar", kosullar)
        assert str(kosullar) in e.value.code and "\n" not in e.value.code
        return e.value.code

    assert "geçerli JSON değil (satır 1, sütun 24)" in kosul_hatasi(b'[{"tip": "zaman_yasak",')
    assert "geçerli JSON değil" in kosul_hatasi(b"")
    assert "UTF-8 değil" in kosul_hatasi("[]".encode("utf-16"))  # PowerShell 5.1'de `>` böyle yazar
    assert "kosullar: eksik" in kosul_hatasi(p.read_bytes())  # koşul yerine program dosyası
    assert "kosullar: eksik" in kosul_hatasi(b'"metin"')
    assert "kosullar.0: 'tip' yazılmamış" in kosul_hatasi(b'[{"zorunlu": true}]')
    assert "kosullar.0: bilinmeyen koşul tipi (olanlar: zaman_yasak, " in kosul_hatasi(b'[{"tip": "yok"}]')
    bos_gun = {"tip": "bos_gun", "hedef_turu": "grup", "hedef_id": "G3"}
    assert "kosullar.1.gun: böyle bir alan yok" in kosul_hatasi(json.dumps([bos_gun, bos_gun | {"gun": 1}]).encode())
    assert "[1] bos_gun: grup 'G9' bölümde yok" in kosul_hatasi(json.dumps([bos_gun, bos_gun | {"hedef_id": "G9"}]).encode())


# --- Ölçüm komutu --------------------------------------------------------------------------------------


def test_olcum_vakalari_ve_tablosu(tmp_path, capsys):
    cikti, ham = tmp_path / "t.md", tmp_path / "t.json"
    yeniden_planlama.main(["--vaka", "1", "--tohum", "1", "--isci", "1", "--cikti", str(cikti), "--json", str(ham)])
    sonuc = json.loads(ham.read_text(encoding="utf-8"))
    assert [(k["bolum"], k["vaka"], k["durum"]) for k in sonuc["kayitlar"]] == [(1, 1, "olculdu"), (2, 1, "olculdu")]
    for k in sonuc["kayitlar"]:
        assert k["baştan"]["gecerli"] and k["koruyarak"]["gecerli"]
        assert k["koruyarak"]["saati_degisen_ders"] <= k["baştan"]["saati_degisen_ders"]
        assert not k["zaten_saglaniyor"] or k["koruyarak"]["tasinan_saat"] == 0
    metin = cikti.read_text(encoding="utf-8")
    assert metin.strip() == capsys.readouterr().out.strip()
    assert "| 1 | hepsi (" in metin and "- Bölüm 2 (18 ders): 1 vaka çekildi, 1 tanesi ölçüldü" in metin


def test_olculemeyen_vaka_gizlenmez():
    """Programı olmayan vaka ortalamaya girmez ama kaç tane olduğu ve nedeni yazılır."""
    celiskili = kosullari_ayristir([
        {"tip": "zaman_zorunlu", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Pazartesi", "Salı"]},
        {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": "H1", "max_saat": 3},
    ])
    yeni, onceki = yeniden_planlama.vaka_olc(1, 1, celiskili), yeniden_planlama.vaka_olc(1, 2, [*celiskili, celiskili[0]])
    assert yeni["durum"] == "yeni program yok (cozumsuz)" and onceki["durum"] == "önceki program yok (cozumsuz)"
    assert "ölçülebilen vaka yok" in yeniden_planlama.tablolar({"kayitlar": [yeni, onceki]})
    olculen = yeniden_planlama.vaka_olc(1, 3, kosullari_ayristir([_yasak("H1", ["Cuma"]), _yasak("H3", ["Cuma"])]))
    metin = yeniden_planlama.tablolar({"kayitlar": [yeni, onceki, olculen]})
    assert "3 vaka çekildi, 1 tanesi ölçüldü (1 vakada yeni program yok (cozumsuz), 1 vakada önceki program yok" in metin


def test_kosul_havuzu_test_setini_kullanmaz(bolum):
    """Bölüm 1'in vakaları geliştirme setinden gelir; test seti ölçüme karışmaz."""
    assert yeniden_planlama.KOSUL_HAVUZU[1].name == "gelistirme_seti.jsonl"
    havuz = yeniden_planlama.kosul_havuzu(1, bolum)
    assert len(havuz) > 20 and len({k.model_dump_json() for k in havuz}) == len(havuz)
