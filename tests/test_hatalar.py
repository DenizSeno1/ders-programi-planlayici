"""Yorumlama hata türleri: metrikler.hata_turleri ve `python -m planlayici.degerlendirme.hatalar`.

Örnekler elle uyduruldu; test setindeki cümlelerle ilgisi yok.
"""

import json
import os
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.degerlendirme import hatalar
from planlayici.degerlendirme.metrikler import (
    HATA_TURLERI, hata_turleri, yorumlama_karsilastir, yorumlama_ozeti,
)
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]


def K(*kosullar: dict) -> list:
    return kosullari_ayristir(list(kosullar))


def ZY(hedef="H1", gunler=("Salı",), saatler=None, zorunlu=True, turu="hoca"):
    return {"tip": "zaman_yasak", "hedef_turu": turu, "hedef_id": hedef,
            "gunler": list(gunler) if gunler else None, "saatler": list(saatler) if saatler else None,
            "zorunlu": zorunlu}


def MAX(hedef="H5", max_saat=3):
    return {"tip": "gunluk_max_saat", "hedef_turu": "hoca", "hedef_id": hedef, "max_saat": max_saat}


def DD(ders="BMT101", derslik="D101", zorunlu=True):
    return {"tip": "ders_derslik", "ders_id": ders, "derslik_id": derslik, "zorunlu": zorunlu}


def AGO(*dersler):
    return {"tip": "ayni_gun_olmasin", "ders_idler": list(dersler)}


def test_tam_eslesmede_hata_yok():
    assert hata_turleri(K(ZY(), MAX()), K(MAX(), ZY())) == {}
    assert hata_turleri(K(), K()) == {}


def test_alan_farklari():
    assert hata_turleri(K(ZY(gunler=("Cuma",))), K(ZY())) == {"gun_saat": 1}
    assert hata_turleri(K(ZY(saatler=(14, 15, 16))), K(ZY(saatler=(15, 16)))) == {"gun_saat": 1}
    # Bir çiftte birden fazla tür olabilir
    assert hata_turleri(K(ZY(gunler=("Cuma",), zorunlu=False)), K(ZY())) == {"gun_saat": 1, "zorunlu_tercih": 1}
    assert hata_turleri(K(MAX(max_saat=4)), K(MAX())) == {"deger": 1}
    assert hata_turleri(K(DD(derslik="AMFI")), K(DD())) == {"deger": 1}


def test_yanlis_tip_ve_yanlis_hedef():
    # Aynı hoca, farklı tip (ör. "perşembe gelemiyor" -> günlük en fazla saat)
    assert hata_turleri(K(MAX(hedef="H3", max_saat=8)), K(ZY(hedef="H3", gunler=("Perşembe",)))) == {"yanlis_tip": 1}
    # Aynı tip, farklı ders
    assert hata_turleri(K(DD(ders="BMT201")), K(DD())) == {"yanlis_hedef": 1}
    # Önce tip+hedef eşleşmesi aranır: doğru hocaya ait koşul yanlış hocaya eşlenmez
    assert hata_turleri(K(ZY(hedef="H2"), ZY(hedef="H1", gunler=("Cuma",))), K(ZY(hedef="H1"))) == {
        "gun_saat": 1, "fazla_kosul": 1,
    }


def test_eksik_ve_fazla_kosul():
    assert hata_turleri(K(), K(ZY(), MAX())) == {"eksik_kosul": 2}
    assert hata_turleri(K(ZY(), DD()), K(ZY())) == {"fazla_kosul": 1}
    # Ne tip ne hedef ortak: biri eksik, biri fazla
    assert hata_turleri(K(DD()), K(MAX())) == {"eksik_kosul": 1, "fazla_kosul": 1}


def test_ikiserli_ayni_gun_olmasin_hata_gorunur():
    # Anlamca eşdeğer ama kanonik değil: kanonik eşleşmenin bilinen sınırı
    tahmin = K(AGO("BMT101", "BMT103"), AGO("BMT101", "BMT105"), AGO("BMT103", "BMT105"))
    assert hata_turleri(tahmin, K(AGO("BMT101", "BMT103", "BMT105"))) == {"yanlis_hedef": 1, "fazla_kosul": 2}


def test_karsilastirma_ve_ozet_hata_turlerini_tasir():
    r = yorumlama_karsilastir(K(ZY(gunler=("Cuma",))), K(ZY()))
    assert r["hata_turleri"] == {"gun_saat": 1}
    s1 = {"zorluk": "kolay", "karsilastirma": r}
    s2 = {"zorluk": "zor", "karsilastirma": yorumlama_karsilastir(K(), K(MAX()))}
    ozet = yorumlama_ozeti([s1, s2])
    assert list(ozet["hata_turleri"]) == list(HATA_TURLERI)  # sıfırlar dahil hepsi
    assert ozet["hata_turleri"]["gun_saat"] == 1 and ozet["hata_turleri"]["eksik_kosul"] == 1
    assert ozet["zorluga_gore"]["zor"]["hata_turleri"]["eksik_kosul"] == 1
    assert ozet["zorluga_gore"]["kolay"]["hata_turleri"]["eksik_kosul"] == 0
    # Eski özetlerde alan yoktu: toplama yine çalışır
    assert yorumlama_ozeti([{"karsilastirma": {k: v for k, v in r.items() if k != "hata_turleri"}}])["hata_turleri"]["gun_saat"] == 0


def test_hatalar_komutu_eski_dosyada_calisir(tmp_path, capsys):
    def ornek(i, tahmin, altin):
        return {"id": f"T{i}", "istek": f"istek {i}", "zorluk": "kolay",
                "tahmin": [k.model_dump() for k in K(*tahmin)], "altin": [k.model_dump() for k in K(*altin)],
                "karsilastirma": {"tam_eslesme": tahmin == altin}}  # hata_turleri alanı yok (eski dosya)

    veri = {
        "ornekler": [ornek(1, [ZY()], [ZY()]), ornek(2, [ZY(gunler=("Cuma",))], [ZY()]), ornek(3, [], [MAX()])],
        "ortam": {"llm": {"model": "deneme-model", "json_modu": "sema"}, "git_commit": "abcdef123"},
    }
    yol = tmp_path / "yorumlama_zincir_20260101_000000.json"
    yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    hatalar.main([str(yol), "--ornekler"])
    cikti = capsys.readouterr().out
    assert "deneme-model" in cikti and "abcdef1" in cikti and "3 örnek, 1 tam eşleşme" in cikti
    assert "gun_saat          1" in cikti and "eksik_kosul       1" in cikti and "yanlis_tip        0" in cikti
    assert "[gun_saat] T2" in cikti and "[eksik_kosul] T3" in cikti and "T1" not in cikti
    # Dosya verilmezse klasördeki en son yorumlama sonucu alınır (test ya da geliştirme seti)
    assert hatalar.en_son_yorumlama(tmp_path) == yol
    gelistirme = tmp_path / "gelistirme_zincir_20260102_000000.json"
    gelistirme.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    os.utime(gelistirme, (yol.stat().st_mtime + 10, yol.stat().st_mtime + 10))
    assert hatalar.en_son_yorumlama(tmp_path) == gelistirme
    (tmp_path / "senaryo_zincir_20260103_000000.json").write_text("{}", encoding="utf-8")
    assert hatalar.en_son_yorumlama(tmp_path) == gelistirme


def test_atlanan_kosullar_ve_basi_kirpik_kimlik():
    uyarilar = [
        "'Orhan Hoca pazartesi gelmesin' tam doğrulanamadı: hoca 'H7' bölümde yok",  # atılma değil
        "Koşul atlandı (Orhan Hoca pazartesi gelmesin): hoca 'H7' bölümde yok",
        "Koşul atlandı (ayni_gun_olmasin): ders 'EEM10' bölümde yok; ders '01' bölümde yok",
        "Koşul atlandı (Lab dersi 3 saatlik blok): EEM105 haftada 2 saat; 3 saatlik bloklara bölünemez",
    ]
    a = hatalar.atlanan_kosullar(uyarilar)
    assert [k["metin"] for k in a] == ["Orhan Hoca pazartesi gelmesin", "ayni_gun_olmasin", "Lab dersi 3 saatlik blok"]
    assert a[0]["kimlikler"] == [("hoca", "H7")]
    assert a[1]["kimlikler"] == [("ders", "EEM10"), ("ders", "01")]
    assert a[2]["kimlikler"] == []  # kimlikle ilgisiz neden
    assert hatalar.atlanan_kosullar(None) == []

    gecerli = hatalar.bolum_kimlikleri(Bolum.yukle(KOK / "veriler" / "ikinci_bolum.json"))
    assert hatalar.basi_kirpik("hoca", "H7", gecerli)  # EH7
    assert hatalar.basi_kirpik("grup", "G4", gecerli)  # EG4
    assert not hatalar.basi_kirpik("hoca", "H9", gecerli)  # EH9 yok
    assert not hatalar.basi_kirpik("ders", "01", gecerli)  # birden çok dersin sonu: belirsiz
    assert not hatalar.basi_kirpik("hoca", "EH7", gecerli)  # kimliğin kendisi


def test_atlanan_komutu_tablo(tmp_path, capsys):
    def sonuc(ad, set_adi, kayitlar, oz_kontrol_yok=True, yontem="zincir", etiket="faz4"):
        anahtar = "senaryolar" if set_adi.startswith("senaryo") else "ornekler"
        veri = {
            "ozet": {}, "ortam": {"llm": {"model": "m1"}},
            "ayarlar": {"set": set_adi, "yontem": yontem, "etiket": etiket, "llm_kontrol_yok": oz_kontrol_yok,
                        "veri": "C:\\baska\\makine\\veriler\\ikinci_bolum.json"},  # başka makinenin yolu
            anahtar: [{"ek": {"uyarilar": u}} for u in kayitlar],
        }
        (tmp_path / f"{ad}.json").write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")

    kirpik = "Koşul atlandı (x): hoca 'H7' bölümde yok"
    uydurma = "Koşul atlandı (y): hoca 'EH99' bölümde yok"
    blok = "Koşul atlandı (z): EEM105 haftada 2 saat; 3 saatlik bloklara bölünemez"
    sonuc("a", "yorumlama2", [[kirpik, uydurma], [blok]])  # 3 atılan, 2'si kimlikten, 1'i kırpık
    sonuc("b", "yorumlama2", [[kirpik], []])  # 1, 1, 1
    sonuc("c", "yorumlama2", [[kirpik]], oz_kontrol_yok=False)  # öz-kontrol açık: ayrı satır
    sonuc("d", "senaryo2", [[kirpik]], yontem="sadece_llm")  # zincir değil: sayılmaz
    sonuc("e", "yorumlama2", [[kirpik]], etiket="faz2")  # etiket süzgecine takılır
    hatalar.main(["--atlanan", "--etiket", "faz3,faz4", "--klasor", str(tmp_path)])
    cikti = capsys.readouterr().out
    assert "| yorumlama2 | m1 | kapalı | 2 | 2.0 | 1.5 | 1.0 |" in cikti
    assert "| yorumlama2 | m1 | açık | 1 | 1.0 | 1.0 | 1.0 |" in cikti
    assert "senaryo2" not in cikti and cikti.count("| yorumlama2 |") == 2
    hatalar.main(["--atlanan", "--etiket", "yok", "--klasor", str(tmp_path)])
    assert "Zincir sonucu yok." in capsys.readouterr().out
