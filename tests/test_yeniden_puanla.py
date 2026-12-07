"""Altın etiket düzeltilince kayıtlı yorumlama sonuçlarını yeniden puanlama testleri."""

import json
from pathlib import Path

import pytest

from planlayici.alan import Bolum
from planlayici.degerlendirme import yeniden_puanla as yp
from planlayici.degerlendirme.calistir import degerlendir_yorumlama
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]
SET = KOK / "deneyler" / "yorumlama_seti.jsonl"


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


@pytest.fixture()
def kayitlar() -> list[dict]:
    return [json.loads(s) for s in SET.read_text(encoding="utf-8").splitlines()[:3]]


def _sonuc(tmp_path, kayitlar, bolum, tahmin_kaynagi=None):
    """Üç örneklik set üzerinde kusursuz yorumlayıcıyla (ya da verilen tahminlerle) sonuç üretir."""
    set_yolu = tmp_path / "set.jsonl"
    set_yolu.write_text("\n".join(json.dumps(k, ensure_ascii=False) for k in kayitlar), encoding="utf-8")
    tahminler = tahmin_kaynagi or {k["istek"]: k["beklenen"] for k in kayitlar}
    sonuc = degerlendir_yorumlama(set_yolu, lambda istek: kosullari_ayristir(tahminler[istek]), bolum)
    sonuc["ayarlar"] = {"set": "yorumlama", "yontem": "zincir", "etiket": "test", "sinir": None}
    sonuc["ortam"] = {"llm": {"model": "mock"}}
    return sonuc


def _altinlar(kayitlar):
    return {k["id"]: kosullari_ayristir(k["beklenen"]) for k in kayitlar}


def test_degisiklik_yoksa_puan_ayni(tmp_path, kayitlar, bolum):
    sonuc = _sonuc(tmp_path, kayitlar, bolum)
    r = yp.yeniden_puanla(sonuc, _altinlar(kayitlar), bolum)
    assert r["degisen"] == [] and r["cikan"] == [] and r["eksik"] == []
    assert r["onceki_oran"] == r["yeni_oran"] == 1.0


def test_duzeltilen_etiket_yeniden_puanlanir(tmp_path, kayitlar, bolum):
    sonuc = _sonuc(tmp_path, kayitlar, bolum)
    altinlar = _altinlar(kayitlar)
    # İkinci örneğin etiketi "düzeltildi": tahmin aynı kalır, artık yeni altınla eşleşmez
    yeni = dict(kayitlar[1]["beklenen"][0], zorunlu=not kayitlar[1]["beklenen"][0]["zorunlu"])
    altinlar[kayitlar[1]["id"]] = kosullari_ayristir([yeni])
    r = yp.yeniden_puanla(sonuc, altinlar, bolum)
    assert r["degisen"] == [kayitlar[1]["id"]]
    assert r["onceki_oran"] == 1.0 and r["yeni_oran"] == pytest.approx(2 / 3)
    ornek = sonuc["ornekler"][1]
    assert ornek["karsilastirma"]["tam_eslesme"] is False
    assert ornek["karsilastirma"]["anlamsal_tam_eslesme"] is False
    assert ornek["altin"][0]["zorunlu"] == yeni["zorunlu"]
    assert sonuc["ozet"]["anlamsal_tam_eslesme_orani"] == pytest.approx(2 / 3)
    assert sonuc["ozet"]["hata_turleri"]["zorunlu_tercih"] == 1


def test_setten_cikan_ornek_sonuctan_cikar_yeni_ornek_listelenir(tmp_path, kayitlar, bolum):
    sonuc = _sonuc(tmp_path, kayitlar, bolum)
    altinlar = _altinlar(kayitlar[:2])
    altinlar["YENI1"] = kosullari_ayristir(kayitlar[0]["beklenen"])
    r = yp.yeniden_puanla(sonuc, altinlar, bolum)
    assert r["cikan"] == [kayitlar[2]["id"]] and r["eksik"] == ["YENI1"]
    assert sonuc["ozet"]["ornek_sayisi"] == 2 and len(sonuc["ornekler"]) == 2


def test_komut_yalnizca_yaz_ile_dosyayi_gunceller(tmp_path, kayitlar, bolum, capsys):
    # Kayıtlı sonuçta Y01'in altını "eski" (yanlış) etiket; model ise setteki şu anki etiketi bulmuş
    gercek = kayitlar[0]
    eski = dict(gercek, beklenen=[dict(gercek["beklenen"][0], gunler=["Pazartesi"])])
    sonuc = _sonuc(tmp_path, [eski], bolum, tahmin_kaynagi={gercek["istek"]: gercek["beklenen"]})
    sonuc["ayarlar"]["sinir"] = 1
    assert sonuc["ozet"]["tam_eslesme_orani"] == 0.0
    klasor = tmp_path / "sonuclar"
    klasor.mkdir()
    dosya = klasor / "yorumlama_zincir_test_20261208_000000.json"
    dosya.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")
    once = dosya.read_text(encoding="utf-8")

    yp.main(["--klasor", str(klasor), "--etiket", "test"])
    assert dosya.read_text(encoding="utf-8") == once
    assert "--yaz" in capsys.readouterr().out

    yp.main(["--klasor", str(klasor), "--etiket", "test", "--yaz"])
    guncel = json.loads(dosya.read_text(encoding="utf-8"))
    assert guncel["ozet"]["tam_eslesme_orani"] == 1.0
    assert guncel["ornekler"][0]["karsilastirma"]["tam_eslesme"] is True
    assert guncel["yeniden_puanlama"][0]["degisen"] == [gercek["id"]]
    assert guncel["yeniden_puanlama"][0]["onceki_tam_eslesme_orani"] == 0.0
    assert "_dosya" not in guncel
    assert "1 sonuç dosyası güncellendi" in capsys.readouterr().out
