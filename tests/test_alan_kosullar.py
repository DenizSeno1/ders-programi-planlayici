"""Alan modeli ve koşul şeması testleri."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from planlayici.alan import Bolum
from planlayici.kosullar import (
    DersBlok,
    DersDerslik,
    ZamanYasak,
    kanonik,
    kosullari_ayristir,
    llm_json_semasi,
    referans_hatalari,
)

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


def test_ornek_veri_yuklenir(bolum):
    assert len(bolum.dersler) == 14
    # 2. sınıf (55 kişi) D-102'ye (50) sığmaz
    uygun = {r.id for r in bolum.uygun_derslikler(bolum.ders("BMT201"))}
    assert uygun == {"D101", "AMFI"}
    assert {r.id for r in bolum.uygun_derslikler(bolum.ders("BMT305"))} == {"LAB1"}


def test_json_ayristirma():
    kosullar = kosullari_ayristir(
        '{"kosullar": [{"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H1",'
        ' "gunler": ["Cuma"], "saatler": null, "zorunlu": true, "agirlik": 5,'
        ' "kaynak_metin": "Ahmet Hoca cuma gelemiyor"}]}'
    )
    assert isinstance(kosullar[0], ZamanYasak)


def test_gecersiz_kosul_reddedilir():
    with pytest.raises(ValidationError):
        ZamanYasak(hedef_turu="hoca", hedef_id="H1")  # gün de saat de yok
    with pytest.raises(ValidationError):
        ZamanYasak(hedef_turu="hoca", hedef_id="H1", gunler=["Cumartesi"])
    with pytest.raises(ValidationError):
        kosullari_ayristir([{"tip": "olmayan_tip"}])


def test_kanonik_anlami_karsilastirir():
    a = ZamanYasak(hedef_turu="grup", hedef_id="G1", gunler=["Cuma", "Pazartesi"], kaynak_metin="x")
    b = ZamanYasak(hedef_turu="grup", hedef_id="G1", gunler=["Pazartesi", "Cuma"], agirlik=9)
    c = ZamanYasak(hedef_turu="grup", hedef_id="G1", gunler=["Pazartesi"])
    assert kanonik(a) == kanonik(b)
    assert kanonik(a) != kanonik(c)


def test_referans_hatalari(bolum):
    assert referans_hatalari(ZamanYasak(hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"]), bolum) == []
    assert referans_hatalari(ZamanYasak(hedef_turu="hoca", hedef_id="H99", gunler=["Cuma"]), bolum)
    # MAT201 haftada 3 saat → 2'lik bloklara bölünemez
    assert referans_hatalari(DersBlok(ders_id="MAT201", blok_uzunlugu=2), bolum)
    # 2. sınıf dersi 50 kişilik D-102'ye konamaz
    assert referans_hatalari(DersDerslik(ders_id="BMT201", derslik_id="D102"), bolum)


def test_llm_semasi_tum_alanlari_zorunlu_kilar():
    sema = llm_json_semasi()
    zy = sema["$defs"]["ZamanYasak"]
    assert {"tip", "hedef_turu", "hedef_id", "gunler", "saatler", "zorunlu"} <= set(zy["required"])
