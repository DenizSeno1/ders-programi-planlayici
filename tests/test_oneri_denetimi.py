"""Uzlaştırıcının yapısal önerileri ve çözücüyle denetimi (mock LLM + gerçek çözücü)."""

import json
from pathlib import Path

import pytest

from planlayici.ajanlar.uzlastirici import Uzlastirici, degisiklik_oku
from planlayici.alan import Bolum
from planlayici.cozucu import coz
from planlayici.kosullar import kosullari_ayristir
from planlayici.llm.istemci import MockIstemci
from planlayici.oneri_denetimi import denetim_ozeti, onerileri_denetle, oneriyi_uygula

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


def _kosul(**alanlar) -> dict:
    return {"zorunlu": True, "agirlik": 5, "kaynak_metin": "", **alanlar}


# Ahmet Hoca (H1) haftada 7 saat ders verir: yalnızca pazartesi + günde en çok 3 saat sığmaz.
YALNIZ_PZT = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1",
                    gunler=["Salı", "Çarşamba", "Perşembe", "Cuma"], saatler=None,
                    kaynak_metin="Ahmet Hoca yalnızca pazartesi gelebiliyor")
MAX3 = _kosul(tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H1", max_saat=3,
              kaynak_metin="Ahmet Hoca günde en fazla 3 saat ders versin")
CUMA_H4 = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H4", gunler=["Cuma"], saatler=None)


def _oneri(metin, no, eylem, yeni=None) -> dict:
    return {"metin": metin, "kosul_no": no, "eylem": eylem, "yeni_kosul": yeni}


@pytest.fixture()
def celiski(bolum):
    """Çelişen iki koşul ve araya konmuş ilgisiz bir koşul: çelişen küme [0, 2]."""
    kosullar = kosullari_ayristir([YALNIZ_PZT, CUMA_H4, MAX3])
    cozum = coz(bolum, kosullar)
    assert cozum.durum == "cozumsuz" and cozum.celisen_kosullar == [0, 2]
    return kosullar, cozum.celisen_kosullar


def test_degisiklik_oku_gecerli_oneriler(bolum, celiski):
    kosullar, celisen = celiski
    d = degisiklik_oku(_oneri("Sınırı 7 yapın", 2, "degistir", {**MAX3, "max_saat": 7}), celisen, kosullar, bolum)
    # kosul_no çelişen kümedeki numaradır (1'den başlar); kosul ise listedeki sıra
    assert (d.eylem, d.kosul, d.durum) == ("degistir", 2, "denenmedi") and d.yeni_kosul.max_saat == 7
    k = degisiklik_oku(_oneri("", 1, "kapat"), celisen, kosullar, bolum)
    assert (k.kosul, k.durum) == (0, "denenmedi") and "kaldırılabilir" in k.metin  # boş metin doldurulur
    # Kaynak metin kullanıcının sözüdür: LLM ne yazarsa yazsın eskisi korunur
    y = degisiklik_oku(_oneri("x", 2, "degistir", {**MAX3, "max_saat": 4, "kaynak_metin": "uydurma"}),
                       celisen, kosullar, bolum)
    assert y.yeni_kosul.kaynak_metin == MAX3["kaynak_metin"]


@pytest.mark.parametrize(
    "oneri, neden",
    [
        (_oneri("x", 3, "kapat"), "numarası"),
        (_oneri("x", "bir", "kapat"), "numarası"),
        (_oneri("x", 1, "sil"), "Bilinmeyen eylem"),
        (_oneri("x", 2, "degistir"), "yeni koşul yazılmamış"),
        (_oneri("x", 2, "degistir", {**MAX3, "max_saat": 99}), "şemaya uymuyor"),
        (_oneri("x", 2, "degistir", {**MAX3, "hedef_id": "H3"}), "hedef"),
        (_oneri("x", 2, "degistir", {**YALNIZ_PZT}), "hedef"),  # başka tipte koşul
        (_oneri("x", 2, "degistir", {**MAX3, "agirlik": 9}), "değişiklik yok"),
        # Gevşetmeyi tercihe çevirmeye kaçırmak ölçütü şişirirdi: tercihin kendi eylemi var
        (_oneri("x", 2, "degistir", {**MAX3, "max_saat": 7, "zorunlu": False}), "tercihe çeviriyor"),
        (_oneri("x", 1, "degistir", {**YALNIZ_PZT, "hedef_id": "H1", "gunler": ["Salı"]}), None),
    ],
)
def test_degisiklik_oku_kurala_uymayanlar(bolum, celiski, oneri, neden):
    kosullar, celisen = celiski
    d = degisiklik_oku(oneri, celisen, kosullar, bolum)
    if neden is None:
        assert d.durum == "denenmedi"
    else:
        assert d.durum == "gecersiz" and neden in d.neden
        assert d.ham == oneri and d.sozluk()["ham"] == oneri  # LLM'in yazdığı hal incelenebilir


def test_metin_oneri_denetlenemez(bolum, celiski):
    kosullar, celisen = celiski
    d = degisiklik_oku("Salı gününü de açın.", celisen, kosullar, bolum)
    assert d.durum == "denetlenemez" and d.kosul is None
    assert degisiklik_oku("  ", celisen, kosullar, bolum) is None


def test_oneriyi_uygula(celiski):
    kosullar, celisen = celiski
    d = degisiklik_oku(_oneri("x", 1, "kapat"), celisen, kosullar, None)
    assert [k.tip for k in oneriyi_uygula(kosullar, d)] == ["zaman_yasak", "gunluk_max_saat"]
    t = degisiklik_oku(_oneri("x", 2, "tercihe_cevir"), celisen, kosullar, None)
    yeni = oneriyi_uygula(kosullar, t)
    assert not yeni[2].zorunlu and kosullar[2].zorunlu  # girdi değişmez


def test_onerileri_denetle_cozen_ve_cozmeyen(bolum, celiski):
    kosullar, celisen = celiski
    oneriler = [
        # 2 gün x 3 saat = 6 < 7: kulağa makul gelir ama çözmez
        _oneri("Salıyı da açın", 1, "degistir", {**YALNIZ_PZT, "gunler": ["Çarşamba", "Perşembe", "Cuma"]}),
        _oneri("Salı ve çarşambayı açın", 1, "degistir", {**YALNIZ_PZT, "gunler": ["Perşembe", "Cuma"]}),
        _oneri("Sınırı 5 yapın", 2, "degistir", {**MAX3, "max_saat": 5}),
        _oneri("Tercihe çevirin", 2, "tercihe_cevir"),
        _oneri("Kapatın", 1, "kapat"),
        _oneri("Bozuk", 9, "kapat"),
    ]
    ds = [degisiklik_oku(o, celisen, kosullar, bolum) for o in oneriler]
    sure = onerileri_denetle(bolum, kosullar, ds)
    assert [d.durum for d in ds] == ["cozmuyor", "cozuyor", "cozmuyor", "cozuyor", "cozuyor", "gecersiz"]
    # Çelişen kümenin üyesi tercihe dönünce program kurulur ama o koşul hiçbir programda sağlanamaz
    assert "tercih olarak da sağlanamaz" in ds[3].neden
    assert "yeni hali de sağlanıyor" in ds[1].neden and "zorunlu koşulları" in ds[0].neden
    assert sure >= 0
    ozet = denetim_ozeti(ds)
    assert (ozet["toplam"], ozet["cozuyor"], ozet["cozmuyor"], ozet["gecersiz"]) == (6, 3, 2, 1)


def test_uzlastirici_yapisal_cevap_ve_tekrarlar(bolum, celiski):
    kosullar, celisen = celiski
    cevap = {"aciklama": "7 saat tek güne sığmıyor.", "oneriler": [
        _oneri("Sınırı 7 yapın", 2, "degistir", {**MAX3, "max_saat": 7}),
        _oneri("Günde 7 saate izin verin", 2, "degistir", {**MAX3, "max_saat": 7}),  # aynı değişiklik
        _oneri("Pazartesi şartını kaldırın", 1, "kapat"),
        _oneri("Geçersiz", 7, "kapat"),
    ]}
    istemci = MockIstemci([json.dumps(cevap)])
    u = Uzlastirici(istemci, bolum).oner(kosullar, celisen)
    assert u.aciklama == "7 saat tek güne sığmıyor."
    assert u.oneriler == ["Sınırı 7 yapın", "Pazartesi şartını kaldırın", "Geçersiz"]
    assert [d.durum for d in u.degisiklikler] == ["denenmedi", "denenmedi", "gecersiz"]
    # LLM'e yapısal şema verildi ve çelişen koşullar numaralı gitti
    sema = istemci.cagrilar[0]["json_semasi"]
    assert sema["properties"]["oneriler"]["items"] == {"$ref": "#/$defs/_YapisalOneri"}
    assert '1. "Ahmet Hoca yalnızca pazartesi gelebiliyor"' in istemci.cagrilar[0]["mesajlar"][1]["content"]
    onerileri_denetle(bolum, kosullar, u.degisiklikler)
    assert [d.durum for d in u.degisiklikler] == ["cozuyor", "cozuyor", "gecersiz"]


def test_uzlastirici_yedege_duser(bolum, celiski):
    kosullar, celisen = celiski
    # Öneri yok ya da yalnızca boş öneri: yedek (kural tabanlı) açıklama, yapısal değişiklik yok
    for cevap in ({"aciklama": "x", "oneriler": []}, {"aciklama": "", "oneriler": [_oneri("a", 1, "kapat")]}):
        u = Uzlastirici(MockIstemci([json.dumps(cevap)]), bolum).oner(kosullar, celisen)
        assert u.degisiklikler == [] and "tercihe çevrilebilir" in u.oneriler[0]


def test_temel_kurallar_cozumsuzse_metin_semasi(bolum):
    istemci = MockIstemci([json.dumps({"aciklama": "Kapasite yetmiyor.", "oneriler": ["Derslik ekleyin."]})])
    u = Uzlastirici(istemci, bolum).oner([], [], temel_kurallar_cozumsuz=True)
    assert u.oneriler == ["Derslik ekleyin."] and u.degisiklikler[0].durum == "denetlenemez"
    assert istemci.cagrilar[0]["json_semasi"]["properties"]["oneriler"]["items"] == {"type": "string"}
