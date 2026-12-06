"""Ajan katmanı testleri (yalnızca MockIstemci, ağ yok)."""

import json
from pathlib import Path

import pytest

from planlayici.ajanlar import (
    AyristirmaHatasi, Ayristirici, Dogrulayici, Uzlastirici, yorumla,
)
from planlayici.ajanlar.ayristirici import llm_cikti_semasi
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum
from planlayici.kosullar import KOSUL_TIPLERI, ZamanYasak, llm_json_semasi
from planlayici.llm.istemci import MockIstemci, istemci_olustur
from planlayici.sadece_llm.uretici import program_uret

BOLUM = Bolum.yukle(Path(__file__).parent.parent / "veriler" / "ornek_bolum.json")

IYI = {"kosullar": [{"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H2",
                     "gunler": ["Salı"], "saatler": None, "zorunlu": True, "agirlik": 5,
                     "kaynak_metin": "Ayşe Hoca salı gelemiyor"}]}
KOTU = {"kosullar": [{**IYI["kosullar"][0], "hedef_id": "H99"}]}
UYGUN = json.dumps({"uygun": True, "sorunlar": []})


def test_json_ayikla():
    assert json_ayikla('{"a": 1}') == {"a": 1}
    assert json_ayikla('Tamam:\n```json\n{"a": [1, 2]}\n```\nBitti.') == {"a": [1, 2]}
    assert json_ayikla('önce metin {"a": {"b": 2}} sonra') == {"a": {"b": 2}}
    with pytest.raises(ValueError):
        json_ayikla("hiç json yok")


def test_json_ayikla_dusunce_bolumunu_atar():
    # Düşüncedeki JSON benzeri metin cevap sanılmamalı
    assert json_ayikla('<think>önce {"yanlis": 1} deneyeyim</think>\n{"a": 1}') == {"a": 1}
    assert json_ayikla('<THINKING>{"x": 0}</THINKING> ```json\n{"a": 2}\n```') == {"a": 2}
    # Açılış etiketi istemde kalmış: cevapta yalnızca kapanış var
    assert json_ayikla('akıl yürütme {"x": 2}\n</think>\n{"a": 3}') == {"a": 3}
    # Yarıda kesilmiş düşünce: cevap yok sayılır, düşüncedeki JSON alınmaz
    with pytest.raises(ValueError):
        json_ayikla('<think>yarım kaldı {"x": 1}')


def test_ayristirici_gecerli():
    ist = MockIstemci([json.dumps(IYI)])
    kosullar = Ayristirici(ist, BOLUM).ayristir("Ayşe Hoca salı gelemiyor")
    assert isinstance(kosullar[0], ZamanYasak) and kosullar[0].hedef_id == "H2"
    assert ist.cagrilar[0]["json_semasi"] == llm_cikti_semasi()


def test_llm_cikti_semasinda_tip_basta():
    # Kısıtlı üretim alanları şema sırasıyla yazdırır. tip sonda kalınca model "tip" yazdığı
    # anda zaman_yasak/zaman_zorunlu seçilemez oluyordu (gerçek modelde görüldü).
    sema, asil = llm_cikti_semasi(), llm_json_semasi()
    turler = {ad: t for ad, t in sema["$defs"].items() if "tip" in t.get("properties", {})}
    assert len(turler) == len(KOSUL_TIPLERI)
    for ad, tanim in turler.items():
        alanlar = list(tanim["properties"])
        assert alanlar[0] == "tip", ad
        assert alanlar[-3:] == ["zorunlu", "agirlik", "kaynak_metin"], ad
        assert tanim["required"] == alanlar, ad
        # Yalnızca sıra değişir: alanlar ve tanımları kosullar.py'deki şemayla aynı
        assert tanim["properties"] == asil["$defs"][ad]["properties"], ad
        assert set(tanim["required"]) == set(asil["$defs"][ad]["required"]), ad
    assert list(asil["$defs"]["ZamanYasak"]["properties"])[0] != "tip"  # asıl şemaya dokunulmadı


def test_kaynak_metin_bossa_istek_yazilir():
    v = {"kosullar": [{**IYI["kosullar"][0], "kaynak_metin": ""}]}
    k = Ayristirici(MockIstemci([json.dumps(v)]), BOLUM).ayristir("istek metni")
    assert k[0].kaynak_metin == "istek metni"


def test_ayristirici_bozuk_json():
    with pytest.raises(AyristirmaHatasi) as e:
        Ayristirici(MockIstemci(["bu json değil"]), BOLUM).ayristir("x")
    assert e.value.ham_cevap == "bu json değil" and e.value.hatalar
    with pytest.raises(AyristirmaHatasi):  # şemaya uymayan
        Ayristirici(MockIstemci(['{"kosullar": [{"tip": "yok"}]}']), BOLUM).ayristir("x")


def test_yorumla_geri_bildirimle_duzelir():
    ist = MockIstemci([json.dumps(KOTU), json.dumps(IYI), UYGUN])
    sonuc = yorumla("Ayşe Hoca salı gelemiyor", Ayristirici(ist, BOLUM), Dogrulayici(ist, BOLUM))
    assert sonuc.gecerli and sonuc.deneme_sayisi == 2
    ikinci = json.dumps(ist.cagrilar[1]["mesajlar"], ensure_ascii=False)
    assert "H99" in ikinci and "bölümde yok" in ikinci


def test_yorumla_deneme_biter():
    ist = MockIstemci([json.dumps(KOTU)] * 2)
    sonuc = yorumla("x", Ayristirici(ist, BOLUM), Dogrulayici(ist, BOLUM), max_deneme=2)
    assert not sonuc.gecerli and sonuc.deneme_sayisi == 2
    assert sonuc.kosullar and sonuc.hatalar


def test_dogrulayici_llm_kontrol_sorun():
    k = Ayristirici(MockIstemci([json.dumps(IYI)]), BOLUM).ayristir("x")
    ist = MockIstemci([json.dumps({"uygun": False, "sorunlar": ["zorunlu olmalı"]})])
    s = Dogrulayici(ist, BOLUM).dogrula("x", k)
    assert not s.gecerli and s.hatalar == ["zorunlu olmalı"]
    assert Dogrulayici(MockIstemci([]), BOLUM, llm_kontrol=False).dogrula("x", k).gecerli


def test_dogrulayici_istemi_semayi_ve_kurallari_icerir():
    """Öz-kontrol şemayı bilmeden "bos_gun tanımsız kural" gibi yanlış alarm veriyordu (geliştirme seti)."""
    from planlayici.ajanlar.istemler import ayristirici_sistem_istemi, dogrulayici_sistem_istemi

    dogrulayici = dogrulayici_sistem_istemi(BOLUM)
    for tip in KOSUL_TIPLERI:
        assert tip in dogrulayici
    assert "soyadıyla" in dogrulayici and "en fazla 3 sorun" in dogrulayici
    # Ayrıştırıcıyla aynı kanonik kuralları görür
    ayristirici = ayristirici_sistem_istemi(BOLUM)
    for kural in ("bitiş saati dilime dahil değildir", "yeter ki"):
        assert kural in ayristirici and kural in dogrulayici


def test_uzlastirici_llm_cevabi_ve_yedek():
    k = Ayristirici(MockIstemci([json.dumps(IYI)]), BOLUM).ayristir("x")
    cevap = json.dumps({"aciklama": "Çakışıyor.", "oneriler": ["A", "B"]})
    o = Uzlastirici(MockIstemci([cevap]), BOLUM).oner(k, [0])
    assert o.aciklama == "Çakışıyor." and o.oneriler == ["A", "B"]
    y = Uzlastirici(MockIstemci(["bozuk"]), BOLUM).oner(k, [0])
    assert "Ayşe Hoca salı gelemiyor" in y.oneriler[0] and "tercihe çevrilebilir" in y.oneriler[0]
    assert Uzlastirici(MockIstemci([]), BOLUM).oner(k, [0]).oneriler  # LLM istisnası da yedeğe düşer


def test_program_uret():
    gecerli = json.dumps({"atamalar": [{"ders_id": "BMT101", "gun": "Salı", "saat": 9, "derslik_id": "D101"}]})
    s = program_uret(MockIstemci([gecerli]), BOLUM, ["Ayşe Hoca salı gelemiyor"])
    assert s.program is not None and s.hata is None and len(s.program.atamalar) == 1
    s = program_uret(MockIstemci(["saçma cevap"]), BOLUM, [])
    assert s.program is None and s.hata and s.ham_cevap == "saçma cevap"
    s = program_uret(MockIstemci(['{"atamalar": [{"ders_id": "X"}]}']), BOLUM, [])
    assert s.program is None and s.hata


def test_program_uret_cozum_yok_diyebilir():
    ist = MockIstemci([json.dumps({"cozum_var": False, "aciklama": "Ayşe Hoca'nın saatleri sığmıyor.",
                                   "atamalar": []})])
    s = program_uret(ist, BOLUM, ["Ayşe Hoca yalnızca salı gelebilir", "günde en fazla 2 saat"])
    assert s.program is None and s.cozum_yok_dedi and s.hata is None
    assert "sığmıyor" in s.aciklama
    # LLM'e verilen şema karar alanını zorunlu kılar; istem de bu imkânı anlatır
    sema = ist.cagrilar[0]["json_semasi"]
    assert {"cozum_var", "aciklama", "atamalar"} <= set(sema["required"])
    assert "cozum_var=false" in ist.cagrilar[0]["mesajlar"][0]["content"]
    # Çözüm var ama atama yok: program sayılmaz, çözüm yok beyanı da sayılmaz
    s = program_uret(MockIstemci(['{"cozum_var": true, "aciklama": "", "atamalar": []}']), BOLUM, [])
    assert s.program is None and not s.cozum_yok_dedi and "boş" in s.hata


def test_istemci_olustur_mock(monkeypatch):
    monkeypatch.setenv("LLM_SAGLAYICI", "mock")
    ist = istemci_olustur()
    assert isinstance(ist, MockIstemci)
    assert json.loads(ist.sohbet([{"role": "user", "content": "x"}])) == {"kosullar": []}
    monkeypatch.setenv("LLM_SAGLAYICI", "openai_uyumlu")
    monkeypatch.setenv("LLM_MODEL", "")
    with pytest.raises(ValueError, match="LLM_MODEL"):
        istemci_olustur()


def test_mock_liste_biterse_hata():
    with pytest.raises(RuntimeError, match="bitti"):
        MockIstemci([]).sohbet([])
