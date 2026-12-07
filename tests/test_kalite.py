"""Program kalitesi: bağımsız ölçütler ve çözücünün kalite aşaması."""

import json
from pathlib import Path

import pytest

from planlayici.alan import Atama, Bolum, Program
from planlayici.cozucu import coz
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.degerlendirme.kalite import program_kalitesi, tablolar
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


@pytest.fixture(scope="module")
def bolum2() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ikinci_bolum.json")


def _senaryo(yol: Path, kimlik: str) -> list:
    s = next(s for s in json.loads(yol.read_text(encoding="utf-8")) if s["id"] == kimlik)
    return kosullari_ayristir(s["beklenen_kosullar"])


def test_program_kalitesi_olcutleri(bolum):
    grup = bolum.gruplar[0].id
    d1, d2 = [d.id for d in bolum.grup_dersleri(grup)][:2]
    program = Program(atamalar=[
        # d1: pazartesi 9-10 bir blok, 14 ayrı blok ve tek saat; iki derslik
        Atama(ders_id=d1, gun="Pazartesi", saat=9, derslik_id="D101"),
        Atama(ders_id=d1, gun="Pazartesi", saat=10, derslik_id="D101"),
        Atama(ders_id=d1, gun="Pazartesi", saat=14, derslik_id="AMFI"),
        # d2: salı tek saat; aynı grubun pazartesisine 12'de bir saat
        Atama(ders_id=d2, gun="Salı", saat=11, derslik_id="D101"),
        Atama(ders_id=d2, gun="Pazartesi", saat=12, derslik_id="D101"),
    ])
    k = program_kalitesi(bolum, program)
    assert k["derslik_degisimi"] == 1
    assert k["parcali_gun"] == 1
    assert k["tek_saatlik_parca"] == 3  # d1 14:00, d2 salı 11:00 ve pazartesi 12:00
    assert k["kalite_cezasi"] == 5
    # grubun pazartesi saatleri 9, 10, 12, 14: 11 ve 13 boş
    assert k["grup_boslugu"] == 2
    assert k["grup_en_yogun_gun"] == 4
    assert program_kalitesi(bolum, Program(atamalar=[]))["kalite_cezasi"] == 0


@pytest.mark.parametrize("veri", ["ornek_bolum.json", "ikinci_bolum.json"])
def test_kalite_asamasi_cezayi_dusurur_kurallari_korur(veri):
    b = Bolum.yukle(KOK / "veriler" / veri)
    kapali = coz(b, [])
    acik = coz(b, [], kalite=True, kalite_siniri_sn=2.0)
    assert kapali.kalite_cezasi is None
    assert acik.durum == "cozuldu" and denetle(b, acik.program, []).gecerli
    # Çözücünün bildirdiği ceza bağımsız ölçütle aynı
    assert acik.kalite_cezasi == program_kalitesi(b, acik.program)["kalite_cezasi"]
    assert acik.kalite_cezasi < program_kalitesi(b, kapali.program)["kalite_cezasi"]
    assert acik.kalite_sure_sn > 0


def test_kalite_tercihlerden_sonra_gelir(bolum):
    kosullar = _senaryo(KOK / "deneyler" / "senaryolar.json", "S6")
    assert any(not k.zorunlu for k in kosullar)
    kapali = coz(bolum, kosullar)
    acik = coz(bolum, kosullar, kalite=True, kalite_siniri_sn=2.0)
    assert acik.ceza <= kapali.ceza
    rapor = denetle(bolum, acik.program, kosullar)
    assert rapor.gecerli and rapor.zorunlu_uyum_orani == 1.0


def test_kalite_cozumsuzde_sonucu_degistirmez(bolum):
    kosullar = _senaryo(KOK / "deneyler" / "senaryolar.json", "S1")
    kapali = coz(bolum, kosullar)
    acik = coz(bolum, kosullar, kalite=True)
    assert (acik.durum, acik.celisen_kosullar) == (kapali.durum, kapali.celisen_kosullar) == ("cozumsuz", [0, 1])
    assert acik.kalite_cezasi is None and acik.kalite_sure_sn == 0.0


def test_kalite_asamasi_tekrarlanabilir(bolum2):
    """Süre deterministik zamanla sınırlandığı için iki koşu aynı programı verir."""
    a = coz(bolum2, [], kalite=True, kalite_siniri_sn=1.0)
    b = coz(bolum2, [], kalite=True, kalite_siniri_sn=1.0)
    anahtar = lambda c: sorted((x.ders_id, x.gun, x.saat, x.derslik_id) for x in c.program.atamalar)  # noqa: E731
    assert anahtar(a) == anahtar(b)


def test_kalite_tablosu():
    kayit = {"bolum": 1, "vaka": "koşulsuz", "durum": "cozuldu", "sure_sn": 0.1, "kalite_sure_sn": 0.0,
             "cozucu_kalite_cezasi": None, "tercih_cezasi": 0, "gecerli": True, "zorunlu_uyum": 1.0,
             "derslik_degisimi": 2, "parcali_gun": 1, "tek_saatlik_parca": 4, "kalite_cezasi": 7, "grup_boslugu": 9,
             "grup_en_yogun_gun": 5}
    sonuc = {
        "sinirlar": [5.0],
        "kayitlar": [kayit | {"ayar": "kapalı"},
                     kayit | {"ayar": "5 sn", "sure_sn": 1.5, "derslik_degisimi": 0, "parcali_gun": 0,
                              "tek_saatlik_parca": 0, "kalite_cezasi": 0, "grup_boslugu": 3}],
        "cozulemez": [{"bolum": 1, "vaka": "S1", "ayni": True}],
    }
    metin = tablolar(sonuc)
    assert "| 1 | senaryo | kapalı | 1 | 1/1 | 7 | 2 | 1 | 4 | 9 | 5 | 0 | 0.1 / 0.1 |" in metin
    assert "| 1 | senaryo | 5 sn | 1 | 1/1 | 0 | 0 | 0 | 0 | 3 | 5 | 0 | 1.5 / 1.5 |" in metin
    assert "kalite açıkken durum ve çelişki kümesi aynı: 1/1" in metin
    assert "| 1 | koşulsuz | 7 (2 / 1 / 4) | 0 (0 / 0 / 0) |" in metin


def test_deney_komutu_kalite_altin(monkeypatch, tmp_path):
    import planlayici.degerlendirme.calistir as c
    from planlayici.degerlendirme.__main__ import main

    monkeypatch.setattr(c, "SONUC_KLASORU", tmp_path)
    monkeypatch.setattr("sys.argv", ["planlayici.degerlendirme", "--set", "senaryo", "--yontem", "altin",
                                     "--kalite", "--kalite-siniri", "1"])
    main()
    sonuc = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    assert sonuc["ayarlar"]["kalite"] is True
    ozet = sonuc["ozet"]
    assert ozet["tam_uyumlu_cozum_orani"] == 1.0 and ozet["celiski_dogru_orani"] == 1.0
    for sen in sonuc["senaryolar"]:
        assert ("kalite_cezasi" in sen["ek"]) and ((sen["ek"]["kalite_cezasi"] is None) == (not sen["cozulebilir"]))
