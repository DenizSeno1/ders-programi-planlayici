"""Anlamsal eşleşme (ikincil ölçüt) testleri."""

import json
from pathlib import Path

import pytest

from planlayici.alan import Bolum
from planlayici.degerlendirme.anlamsal import anlam_atomlari, anlamsal_karsilastir, anlamsal_tablosu
from planlayici.degerlendirme.calistir import degerlendir_yorumlama
from planlayici.degerlendirme.metrikler import yorumlama_karsilastir
from planlayici.degerlendirme.rapor import sonuclari_yukle, tekrar_tablosu
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]
SETLER = {
    "ornek_bolum.json": ["yorumlama_seti.jsonl", "gelistirme_seti.jsonl"],
    "ikinci_bolum.json": ["ikinci_bolum/yorumlama_seti.jsonl"],
}


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


def K(*kosullar):
    return kosullari_ayristir(list(kosullar))


def esit(bolum, a, b) -> bool:
    return anlamsal_karsilastir(a, b, bolum)["anlamsal_tam_eslesme"]


def zy(hedef_turu, hedef_id, gunler=None, saatler=None, zorunlu=True):
    return {"tip": "zaman_yasak", "hedef_turu": hedef_turu, "hedef_id": hedef_id, "gunler": gunler,
            "saatler": saatler, "zorunlu": zorunlu}


def test_ayni_anlamin_farkli_yazilislari(bolum):
    # Bütün gün: saatler null ile 9-16
    assert esit(bolum, K(zy("hoca", "H1", ["Perşembe"], list(range(9, 17)))), K(zy("hoca", "H1", ["Perşembe"])))
    # "Yalnızca sabah" = "öğleden sonra olmasın"
    sabah = {"tip": "zaman_zorunlu", "hedef_turu": "ders", "hedef_id": "MAT101", "gunler": None,
             "saatler": [9, 10, 11, 12]}
    assert esit(bolum, K(sabah), K(zy("ders", "MAT101", None, [13, 14, 15, 16])))
    # Hoca hedefi = hocanın dersleri tek tek (H1: MAT101, MAT201)
    dersler = sorted(d.id for d in bolum.hoca_dersleri("H1"))
    assert dersler == ["MAT101", "MAT201"]
    assert esit(bolum, K(zy("hoca", "H1", ["Cuma"])), K(*(zy("ders", d, ["Cuma"]) for d in dersler)))
    # Üç ders için tek ayni_gun_olmasin = üç ikili
    uclu = {"tip": "ayni_gun_olmasin", "ders_idler": ["BMT303", "BMT305", "BMT307"]}
    ikililer = [{"tip": "ayni_gun_olmasin", "ders_idler": list(c)}
                for c in (["BMT303", "BMT305"], ["BMT305", "BMT307"], ["BMT303", "BMT307"])]
    assert esit(bolum, K(uclu), K(*ikililer))
    assert not esit(bolum, K(uclu), K(*ikililer[:2]))
    # Aynı atomun zorunlusu tercihini kapsar; tekrar eden koşul fark yaratmaz
    assert esit(bolum, K(zy("hoca", "H1", ["Cuma"]), zy("hoca", "H1", ["Cuma"], zorunlu=False)),
                K(zy("hoca", "H1", ["Cuma"])))
    assert esit(bolum, K(zy("hoca", "H1", ["Cuma"]), zy("hoca", "H1", ["Cuma"])), K(zy("hoca", "H1", ["Cuma"])))
    # Kanonik eşleşme bunların hiçbirini tutmaz (örnek: saat listesi)
    assert not yorumlama_karsilastir(K(zy("hoca", "H1", ["Perşembe"], list(range(9, 17)))),
                                     K(zy("hoca", "H1", ["Perşembe"])))["tam_eslesme"]


def test_anlam_farki_yakalanir(bolum):
    cuma = K(zy("hoca", "H1", ["Cuma"]))
    assert not esit(bolum, K(zy("hoca", "H1", ["Cuma"], zorunlu=False)), cuma)  # zorunlu ↔ tercih
    assert not esit(bolum, K(zy("hoca", "H1", ["Perşembe"])), cuma)  # gün
    assert not esit(bolum, K(zy("hoca", "H1", ["Cuma"], [9, 10, 11, 12])), cuma)  # saat
    assert not esit(bolum, K(zy("hoca", "H2", ["Cuma"])), cuma)  # hedef
    assert not esit(bolum, [], cuma)
    r = anlamsal_karsilastir(K(zy("hoca", "H1", ["Cuma"], [9, 10, 11, 12])), cuma, bolum)
    assert r["eksik_atom"] == 8 and r["fazla_atom"] == 0  # 2 ders × 4 öğleden sonra saati
    # Bölümde olmayan kimlik hiçbir şeyle eşleşmez
    assert not esit(bolum, K(zy("hoca", "H99", ["Cuma"])), cuma)
    assert not esit(bolum, K(zy("hoca", "H99", ["Cuma"])), K(zy("hoca", "H98", ["Cuma"])))
    blok = {"tip": "ders_blok", "ders_id": "BMT301", "blok_uzunlugu": 2}
    assert not esit(bolum, K(blok), K(blok | {"blok_uzunlugu": 4}))
    maxs = {"tip": "gunluk_max_saat", "hedef_turu": "grup", "hedef_id": "G1", "max_saat": 4}
    assert esit(bolum, K(maxs), K(maxs)) and not esit(bolum, K(maxs), K(maxs | {"max_saat": 3}))


@pytest.mark.parametrize("veri", sorted(SETLER))
def test_altin_etiketlerin_hepsi_atomlanir(veri):
    """Bütün altın koşullar hatasız atomlara ayrılır; her biri en az bir atom verir; kanonik olarak
    aynı iki etiket anlamca da aynıdır (kanonik eşleşme anlamsalı gerektirir)."""
    b = Bolum.yukle(KOK / "veriler" / veri)
    for yol in SETLER[veri]:
        for satir in (KOK / "deneyler" / yol).read_text(encoding="utf-8").splitlines():
            if not satir.strip():
                continue
            kosullar = kosullari_ayristir(json.loads(satir)["beklenen"])
            for k in kosullar:
                atomlar = anlam_atomlari([k], b)
                assert atomlar and not any(a[0] == "gecersiz" for a in atomlar), k
            assert esit(b, list(reversed(kosullar)), kosullar)


def test_degerlendir_yorumlama_anlamsal(bolum, tmp_path):
    set_yolu = tmp_path / "set.jsonl"
    altin = [zy("hoca", "H1", ["Perşembe"])]
    set_yolu.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in [
        {"id": "T1", "istek": "a", "zorluk": "kolay", "beklenen": altin},
        {"id": "T2", "istek": "b", "zorluk": "kolay", "beklenen": altin},
    ]), encoding="utf-8")
    tahminler = {"a": K(zy("hoca", "H1", ["Perşembe"], list(range(9, 17)))), "b": K(zy("hoca", "H1", ["Cuma"]))}
    sonuc = degerlendir_yorumlama(set_yolu, lambda istek: tahminler[istek], bolum)
    k1, k2 = (o["karsilastirma"] for o in sonuc["ornekler"])
    assert not k1["tam_eslesme"] and k1["anlamsal_tam_eslesme"]
    assert not k2["tam_eslesme"] and not k2["anlamsal_tam_eslesme"]
    assert sonuc["ozet"]["tam_eslesme_orani"] == 0.0 and sonuc["ozet"]["anlamsal_tam_eslesme_orani"] == 0.5
    # Bölüm verilmezse eski davranış
    eski = degerlendir_yorumlama(set_yolu, lambda istek: tahminler[istek])
    assert "anlamsal_tam_eslesme_orani" not in eski["ozet"]


def _sonuc_dosyasi(klasor, ad, kontrol_yok, tahmin_saatleri, zaman):
    altin = K(zy("hoca", "H1", ["Perşembe"]))
    tahmin = K(zy("hoca", "H1", ["Perşembe"], tahmin_saatleri))
    ornek = {"id": "Y34", "tahmin": [k.model_dump() for k in tahmin], "altin": [k.model_dump() for k in altin],
             "karsilastirma": yorumlama_karsilastir(tahmin, altin)}
    veri = {"ozet": {"tam_eslesme_orani": 1.0 if ornek["karsilastirma"]["tam_eslesme"] else 0.0},
            "ayarlar": {"set": "yorumlama", "yontem": "zincir", "sinir": None, "etiket": "faz3",
                        "llm_kontrol_yok": kontrol_yok},
            "ortam": {"zaman": zaman, "llm": {"model": "m1", "dusunme": "none"}, "istem_surumu": "abc"},
            "ornekler": [ornek]}
    (klasor / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def test_kayitli_sonuclardan_yeniden_hesap(tmp_path):
    _sonuc_dosyasi(tmp_path, "a.json", True, list(range(9, 17)), "2026-12-20T10:00:00")  # gösterim farkı
    _sonuc_dosyasi(tmp_path, "b.json", True, None, "2026-12-20T10:01:00")  # kanonik doğru
    _sonuc_dosyasi(tmp_path, "c.json", False, [9, 10], "2026-12-20T10:02:00")  # yanlış
    sonuclar = sonuclari_yukle(tmp_path)
    tablo = anlamsal_tablosu(sonuclar)
    assert "| yorumlama | m1 | kapalı | 2 | 0.50 ± 0.71 | 1.00 ± 0.00 | Y34 (1/2) | 0 |" in tablo
    assert "| yorumlama | m1 | açık | 1 | 0.00 | 0.00 | – | 0 |" in tablo
    # Rapor, alanı olmayan eski dosyalarda ikincil ölçütü örneklerden hesaplar
    tekrar = tekrar_tablosu(sonuclar, etiket="faz3")
    assert "| Yorumlama anlamsal tam eşleşme (ikincil) | 1.00 ± 0.00 | 0.00 | – | – |" in tekrar
