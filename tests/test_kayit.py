"""Kayıttan oynatma: anahtar, kaydetme/oynatma, panel entegrasyonu ve repodaki demo kaydının güncelliği."""

import json
import math

import pytest

from planlayici.llm import kayit
from planlayici.llm.istemci import MockIstemci
from planlayici.llm.kayit import (
    KaydedenIstemci,
    KayitDosyasi,
    KayitHatasi,
    OynatanIstemci,
    anahtar,
    oynatan_kur,
)
from planlayici.panel import islemler

M = [{"role": "system", "content": "sistem"}, {"role": "user", "content": "Bağlam\nAhmet Hoca cuma gelemiyor"}]
CUMA_H1 = {"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Cuma"], "saatler": None,
           "zorunlu": True, "agirlik": 5, "kaynak_metin": ""}


def _mock(cevaplar, model="mock-model") -> MockIstemci:
    istemci = MockIstemci(cevaplar)
    istemci.model = model
    return istemci


def test_anahtar_tum_istege_bagli():
    a = anahtar("m", M, {"type": "object"})
    assert a == anahtar("m", [dict(reversed(list(x.items()))) for x in M], {"type": "object"})  # sıra önemsiz
    assert a != anahtar("m2", M, {"type": "object"})
    assert a != anahtar("m", M, None)
    assert a != anahtar("m", [M[0], {**M[1], "content": M[1]["content"] + "."}], {"type": "object"})


def test_kaydet_sonra_oynat(tmp_path):
    dosya = tmp_path / "kayit.json"
    canli = _mock(["cevap-1", "cevap-2"])
    k = KaydedenIstemci(canli, KayitDosyasi.ac(dosya, olustur=True))
    assert k.sohbet(M) == "cevap-1"
    assert k.sohbet(M) == "cevap-1" and canli.cagri_sayisi == 1  # ikinci kez LLM'e gitmedi
    assert (k.cagri_sayisi, k.kayittan) == (2, 1)
    veri = json.loads(dosya.read_text(encoding="utf-8"))
    (kayit_,) = veri["kayitlar"].values()
    assert kayit_["model"] == "mock-model" and kayit_["ozet"] == "Ahmet Hoca cuma gelemiyor"
    assert veri["istem_surumu"] == kayit.istem_surumu() and kayit_["istem"] == kayit.istem_surumu()
    assert k.bilgi()["kayit"] == "kaydet"

    o = oynatan_kur(None, dosya)  # tek model kendiliğinden seçilir
    assert o.model == "mock-model" and o.sohbet(M) == "cevap-1" and o.cagri_sayisi == 1
    with pytest.raises(KayitHatasi, match="kayıtta yok"):
        o.sohbet([M[0], {"role": "user", "content": "Yeni bir istek"}])
    assert o.eksik == ["Yeni bir istek"] and o.bilgi()["saglayici"] == "kayit"
    with pytest.raises(KayitHatasi, match="kaydı yok"):
        oynatan_kur("baska-model", dosya)


def test_kayit_dosyasi_hatalari(tmp_path):
    with pytest.raises(KayitHatasi, match="bulunamadı"):
        KayitDosyasi.ac(tmp_path / "yok.json")
    assert KayitDosyasi.ac(tmp_path / "yok.json", olustur=True).kayitlar == {}
    bozuk = tmp_path / "bozuk.json"
    bozuk.write_text("{", encoding="utf-8")
    with pytest.raises(KayitHatasi, match="okunamadı"):
        KayitDosyasi.ac(bozuk)
    bozuk.write_text(json.dumps({"surum": 99, "kayitlar": {}}), encoding="utf-8")
    with pytest.raises(KayitHatasi, match="biçimi"):
        KayitDosyasi.ac(bozuk)
    iki = KayitDosyasi(tmp_path / "iki.json")
    iki.ekle("a", {"model": "x", "istem": "eski", "cevap": "1"})
    iki.ekle("b", {"model": "y", "istem": "eski", "cevap": "2"})
    with pytest.raises(KayitHatasi, match="2 model"):
        oynatan_kur(None, iki.yol)
    ozet = KayitDosyasi.ac(iki.yol).ozet()
    assert ozet["kayit_sayisi"] == 2 and ozet["modeller"] == ["x", "y"] and not ozet["guncel"]


@pytest.fixture
def oynatma(tmp_path, monkeypatch):
    """Panelin bir planlama işini mock LLM'le kaydeder, sonra paneli kayıttan oynatmaya alır."""
    dosya = tmp_path / "demo.json"
    canli = _mock([json.dumps({"kosullar": [CUMA_H1]})])
    monkeypatch.setattr(islemler, "canli_istemci", lambda model: canli)
    monkeypatch.setenv("LLM_KAYIT", "kaydet")
    monkeypatch.setenv("LLM_KAYIT_DOSYASI", str(dosya))
    s = islemler.planla_isi(islemler.Is("planla"), 1, ["Ahmet Hoca cuma gelemiyor"], "mock-model", llm_kontrol=False)
    assert s["llm"]["kayit"] == "kaydet" and canli.cagri_sayisi == 1
    monkeypatch.setenv("LLM_KAYIT", "oynat")
    monkeypatch.setattr(islemler, "canli_istemci", lambda model: pytest.fail("oynatmada LLM çağrılmamalı"))
    return s


def test_panel_kayittan_oynatma(oynatma):
    d = islemler.llm_durumu()
    assert d["ulasilabilir"] and d["modeller"] == ["mock-model"] and d["onerilen_model"] == "mock-model"
    assert d["kayit"]["kip"] == "oynat" and d["kayit"]["kayit_sayisi"] == 1 and d["kayit"]["guncel"]
    assert isinstance(islemler.istemci_kur(None), OynatanIstemci)

    s = islemler.planla_isi(islemler.Is("planla"), 1, ["Ahmet Hoca cuma gelemiyor"], "mock-model", llm_kontrol=False)
    assert s["kosullar"] == oynatma["kosullar"] and s["cozum"]["durum"] == "cozuldu"
    assert s["llm"]["kayit"] == "oynat" and s["kullanim"]["cagri_sayisi"] == 1
    with pytest.raises(KayitHatasi, match="kayıtta yok"):
        islemler.planla_isi(islemler.Is("planla"), 1, ["Mehmet Hoca salı gelemiyor"], "mock-model", llm_kontrol=False)
    with pytest.raises(islemler.PanelHatasi, match="kaydı yok"):
        islemler.istemci_kur("baska-model")

    # Isıtma ve boşaltma LLM'e gitmez
    is_ = islemler.Is("isit")
    assert islemler.isit_isi(is_, "mock-model") == {"model": "mock-model", "cevap": ""}
    assert is_.sozluk()["adimlar"][0]["ad"] == "Kayıttan oynatma"
    with pytest.raises(islemler.PanelHatasi, match="Kayıttan oynatmada"):
        islemler.model_bosalt("mock-model")


def test_panel_kayit_ayari_hatali(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_KAYIT", "oynatma")
    d = islemler.llm_durumu()
    assert not d["ulasilabilir"] and "LLM_KAYIT" in d["hata"]
    with pytest.raises(islemler.PanelHatasi, match="LLM_KAYIT"):
        islemler.istemci_kur("m")
    monkeypatch.setenv("LLM_KAYIT", "oynat")
    monkeypatch.setenv("LLM_KAYIT_DOSYASI", str(tmp_path / "yok.json"))
    d = islemler.llm_durumu()
    assert not d["ulasilabilir"] and "bulunamadı" in d["hata"]


def test_demo_akislari_her_senaryoyu_kapsar():
    akislar = kayit.demo_akislari()
    senaryolar = islemler.senaryolar()
    cozumsuz = sum(not s["cozulebilir"] for s in senaryolar)
    ornek = len(islemler.ORNEK_ISTEKLER[1])
    # örnek isteklerin her alt kümesi ve sırası kıyasla (bütünü kendi sırasıyla zaten iki akışta)
    sirali = sum(math.perm(ornek, n) for n in range(1, ornek + 1)) - 1
    assert len(akislar) == 2 * len(senaryolar) + cozumsuz + 2 + sirali
    assert len({a["ad"] for a in akislar}) == len(akislar)
    planla = [a for a in akislar if a["tur"] == "planla"]
    for s in senaryolar:
        assert {(a["llm_kontrol"], a["kiyas"]) for a in planla if a["istekler"] == s["istekler"]} == {
            (True, True), (False, False)}
    assert any(a["istekler"] == list(islemler.ORNEK_ISTEKLER[1]) for a in planla)


def test_repodaki_demo_kaydi_eksiksiz_oynar():
    """veriler/demo_kaydi.json bütün demo akışlarını LLM'siz oynatabilmeli.

    Bu test kırılırsa istemler, bölüm verisi ya da senaryolar değişmiştir: canlı modelle yeniden
    kaydedin (python -m planlayici.llm.kayit --kaydet --sifirdan) ve kaydı commit'leyin.
    """
    d = kayit.demo_denetle(kayit.VARSAYILAN_DOSYA, yazdir=lambda *_: None)
    assert d["guncel"], f"kayıt eski istem sürümüyle: {d['istem_surumleri']} ≠ {d['guncel_istem_surumu']}"
    assert d["eksikler"] == [] and d["tam_akis"] == d["akis"]
    # Kullanılmayan kayıt hata değil: panelde --kaydet ile eklenen kendi akışlarınız olabilir
