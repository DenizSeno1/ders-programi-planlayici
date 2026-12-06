"""Uçtan uca zincir testleri (mock LLM + gerçek çözücü)."""

import json
from pathlib import Path

import pytest

from planlayici.alan import Bolum
from planlayici.boru_hatti import planla
from planlayici.llm.istemci import MockIstemci

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


def _kosul(**alanlar) -> dict:
    temel = {"zorunlu": True, "agirlik": 5, "kaynak_metin": ""}
    return {**temel, **alanlar}


def _cuma_yasak(hoca: str) -> dict:
    return _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id=hoca, gunler=["Cuma"], saatler=None)


def test_cozulebilir_istek(bolum):
    istemci = MockIstemci([json.dumps({"kosullar": [_cuma_yasak("H1")]})])
    sonuc = planla(["Ahmet Hoca cuma gelemiyor"], bolum, istemci, llm_kontrol=False)
    assert sonuc.durum == "cozuldu"
    assert len(sonuc.kosullar) == 1 and sonuc.uzlasma is None
    h1_dersleri = {d.id for d in bolum.hoca_dersleri("H1")}
    assert all(
        a.gun != "Cuma" for a in sonuc.cozum.program.atamalar if a.ders_id in h1_dersleri
    )


def test_celiskide_uzlasma_onerisi(bolum):
    # H1 haftada 7 saat; yalnızca pazartesi + günde en fazla 3 saat → sığmaz
    yalniz_pzt = _kosul(
        tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1",
        gunler=["Salı", "Çarşamba", "Perşembe", "Cuma"], saatler=None,
        kaynak_metin="Ahmet Hoca yalnızca pazartesi gelebiliyor",
    )
    max3 = _kosul(
        tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H1", max_saat=3,
        kaynak_metin="Ahmet Hoca günde en fazla 3 saat ders verebilir",
    )
    uzlasma = json.dumps({"aciklama": "Ahmet Hoca'nın 7 saati tek güne 3 saatle sığmıyor.",
                          "oneriler": ["Salı gününü de açın."]})
    istemci = MockIstemci([
        json.dumps({"kosullar": [yalniz_pzt]}),
        json.dumps({"kosullar": [max3]}),
        uzlasma,
    ])
    sonuc = planla(["istek 1", "istek 2"], bolum, istemci, llm_kontrol=False)
    assert sonuc.durum == "cozumsuz"
    assert sonuc.cozum.celisen_kosullar == [0, 1]
    assert sonuc.uzlasma is not None and sonuc.uzlasma.oneriler == ["Salı gününü de açın."]


def test_gecersiz_referans_cozucuye_gitmez(bolum):
    # Doğrulayıcı H99'u 3 denemede de reddeder; koşul atlanır, program yine üretilir
    kotu = json.dumps({"kosullar": [_cuma_yasak("H99")]})
    istemci = MockIstemci([kotu, kotu, kotu])
    sonuc = planla(["Olmayan Hoca cuma gelemiyor"], bolum, istemci, llm_kontrol=False)
    assert sonuc.durum == "cozuldu"
    assert sonuc.kosullar == []
    assert sonuc.uyarilar
