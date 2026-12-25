"""Panel testleri: işlemler (HTTP'siz), arka plan işleri ve yerel HTTP sunucusu. LLM yerine mock."""

import json
import socket
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from planlayici.alan import Bolum
from planlayici.boru_hatti import isteklerden_kosullar
from planlayici.cozucu import coz
from planlayici.kosullar import kosullari_ayristir
from planlayici.llm.istemci import MockIstemci, yerel_adres, yerel_agda_mi
from planlayici.panel import deneyler, islemler
from planlayici.panel.sunucu import PanelSunucusu

KOK = Path(__file__).resolve().parents[1]


def _senaryo(kimlik: str) -> dict:
    return next(s for s in islemler.senaryolar() if s["id"] == kimlik)


def _kosul(**alanlar) -> dict:
    return {"zorunlu": True, "agirlik": 5, "kaynak_metin": "", **alanlar}


CUMA_H1 = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"], saatler=None)


def _mock(cevaplar) -> MockIstemci:
    istemci = MockIstemci(cevaplar)
    istemci.model = "mock-model"
    return istemci


# --- veri ve LLM'siz çözüm ---------------------------------------------------------------------


def test_bolum_ve_senaryolar():
    b1, b2 = islemler.bolum_sozlugu(1), islemler.bolum_sozlugu(2)
    assert (len(b1["dersler"]), b1["toplam_saat"], len(b1["gruplar"])) == (14, 40, 3)
    assert (len(b2["dersler"]), b2["toplam_saat"], len(b2["gruplar"])) == (18, 50, 4)
    assert sum(g["saat"] for g in b1["gruplar"]) == 40
    assert all(d["uygun_derslikler"] for d in b1["dersler"] + b2["dersler"])
    kimlikler = [s["id"] for s in islemler.senaryolar()]
    assert kimlikler[:8] == [f"S{i}" for i in range(1, 9)] and kimlikler[8:] == [f"ES{i}" for i in range(1, 7)]
    with pytest.raises(islemler.PanelHatasi):
        islemler.bolum_sozlugu(3)


def test_coz_cozulebilir_senaryo():
    s = _senaryo("S7")
    sonuc = islemler.coz_yukle(1, s["beklenen_kosullar"], kalite=True)
    c = sonuc["cozum"]
    assert c["durum"] == "cozuldu" and c["gecerli"]
    assert len(c["atamalar"]) == 40 and c["temel_ihlaller"] == []
    assert c["kosul_sonuclari"] == [True] * len(s["beklenen_kosullar"])
    assert c["kalite"]["kalite_cezasi"] == c["kalite_cezasi"]
    assert sonuc["uzlasma"] is None
    assert all(k["aciklama"] for k in sonuc["kosullar"])


def test_coz_celiskili_senaryo_kural_tabanli_aciklama():
    sonuc = islemler.coz_yukle(1, _senaryo("S4")["beklenen_kosullar"], kalite=False)
    c = sonuc["cozum"]
    assert c["durum"] == "cozumsuz" and c["atamalar"] is None
    assert c["celisen_kosullar"] == [0, 1] and not c["temel_kurallar_cozumsuz"]
    assert sonuc["uzlasma"]["kaynak"] == "kural" and sonuc["uzlasma"]["oneriler"]


def test_coz_onceki_programi_korur_ya_da_bastan_kurar():
    kosullar = _senaryo("S7")["beklenen_kosullar"]
    onceki = islemler.coz_yukle(1, kosullar)
    assert onceki["degisim"] is None  # önceki program verilmedi
    atamalar = onceki["cozum"]["atamalar"]
    dersler = {d["id"]: d for d in islemler.bolum_sozlugu(1)["dersler"]}
    gun = next(a["gun"] for a in atamalar if dersler[a["ders_id"]]["hoca_id"] == "H3")
    yeni = [*kosullar, _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H3", gunler=[gun], saatler=None)]
    korunan = islemler.coz_yukle(1, yeni, onceki=atamalar)
    bastan = islemler.coz_yukle(1, yeni, onceki=atamalar, koru=False)
    k, b = korunan["degisim"], bastan["degisim"]
    assert korunan["cozum"]["gecerli"] and bastan["cozum"]["gecerli"]
    assert (k["korundu"], k["kanitli"], b["korundu"], b["kanitli"]) == (True, True, False, False)
    assert 1 <= k["saati_degisen_ders"] < b["saati_degisen_ders"] and k["toplam_ders"] == 14
    assert {x["ders_id"] for x in k["dersler"]} <= set(dersler)
    # Aynı koşullar, aynı program: hiçbir ders yer değiştirmez
    ayni = islemler.coz_yukle(1, yeni, onceki=korunan["cozum"]["atamalar"])
    assert ayni["cozum"]["atamalar"] == korunan["cozum"]["atamalar"] and ayni["degisim"]["dersler"] == []


def test_onceki_program_okunamazsa():
    with pytest.raises(islemler.PanelHatasi, match="Önceki program okunamadı"):
        islemler.coz_yukle(1, [], onceki=[{"ders_id": "MAT101", "gun": "Pazar", "saat": 9, "derslik_id": "AMFI"}])
    with pytest.raises(islemler.PanelHatasi, match="bu bölümün değil"):
        islemler.coz_yukle(1, [], onceki=[{"ders_id": "EEM105", "gun": "Cuma", "saat": 9, "derslik_id": "Z10"}])


def test_gevset_yukle():
    kosullar = _senaryo("S4")["beklenen_kosullar"]
    celisen = islemler.coz_yukle(1, kosullar, kalite=False)["cozum"]["celisen_kosullar"]
    oneriler = islemler.gevset_yukle(1, kosullar, celisen)["oneriler"]
    assert [o["kosul"] for o in oneriler] == celisen and all(o["durum"] == "cozuyor" for o in oneriler)
    for o in oneriler:
        # Arayüz yeni koşulu olduğu gibi tabloya koyar: açıklaması ve ilgili dersleri de gelir
        assert o["yeni_kosul"]["aciklama"] and o["yeni_kosul"]["ilgili_dersler"]
        yeni = [*kosullar]
        yeni[o["kosul"]] = o["yeni_kosul"]["kosul"]
        assert islemler.coz_yukle(1, yeni, kalite=False)["cozum"]["durum"] == "cozuldu"
    tercih = [{**kosullar[0], "zorunlu": False}, *kosullar[1:]]
    for liste, bozuk in ((kosullar, None), (kosullar, [99]), (kosullar, [True]), (kosullar, "01"), (tercih, [0])):
        with pytest.raises(islemler.PanelHatasi, match="celisen"):
            islemler.gevset_yukle(1, liste, bozuk)


def test_kosul_dogrula_ve_hata_mesajlari():
    k = islemler.kosul_dogrula(1, CUMA_H1)
    assert "Cuma" in k["aciklama"] and set(k["ilgili_dersler"]) == {"MAT101", "MAT201"}
    with pytest.raises(islemler.PanelHatasi, match="H99"):
        islemler.kosul_dogrula(1, {**CUMA_H1, "hedef_id": "H99"})
    with pytest.raises(islemler.PanelHatasi, match="^Koşul geçersiz") as hata:
        islemler.kosul_dogrula(1, {"tip": "ders_blok", "ders_id": "BMT301", "zorunlu": True})
    assert "Value error" not in str(hata.value)
    # Arayüzün eklediği alanlar (aciklama, etkin…) koşul şemasına girmeden atılır
    assert islemler.kosullari_oku([{**CUMA_H1, "aciklama": "x", "etkin": True}])[0].hedef_id == "H1"


def test_yerel_adres():
    assert yerel_adres("http://localhost:11434/v1") == "http://127.0.0.1:11434/v1"
    assert yerel_adres("http://localhostx:1/v1") == "http://localhostx:1/v1"
    assert yerel_adres("https://example.com/localhost") == "https://example.com/localhost"
    for yerel in ("http://localhost:11434/v1", "http://127.0.0.1:1", "http://[::1]:1/v1", "http://192.168.1.20:11434/v1"):
        assert yerel_agda_mi(yerel)
    for uzak in ("https://api.openai.com/v1", "http://8.8.8.8/v1", "http://localhost.example.com/v1", ""):
        assert not yerel_agda_mi(uzak)


# --- deney sonuçları özeti ---------------------------------------------------------------------


def _yaz(klasor, ad, set_adi, yontem, ozet, etiket="faz3", model="m1", senaryolar=None, ornekler=None):
    veri = {
        "ozet": ozet,
        "ayarlar": {"set": set_adi, "yontem": yontem, "sinir": None, "etiket": etiket, "llm_kontrol_yok": True},
        "ortam": {
            "zaman": f"2026-12-20T10:00:{len(list(klasor.iterdir())):02d}", "git_commit": "c1",
            "git_degisiklik_var": False, "istem_surumu": "abc",
            "llm": None if yontem == "altin" else {"model": model, "dusunme": "none"},
            "llm_kullanim": None if yontem == "altin" else
            {"cagri_sayisi": 1, "prompt_token": 1, "cevap_token": 1, "kesilen_cevap": 0},
        },
    }
    if senaryolar is not None:
        veri["senaryolar"] = senaryolar
    if ornekler is not None:
        veri["ornekler"] = ornekler
    (klasor / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def _yorumlama(tam):
    return {"ornek_sayisi": 40, "mikro_f1": tam, "tam_eslesme_orani": tam, "hatali_ornek_sayisi": 0,
            "zorluga_gore": {}, "dogrulama": {"ilk_denemede_gecerli_orani": 1.0}, "ortalama_sure_sn": 1.0}


def _senaryo_ozeti(oran):
    return {"senaryo_sayisi": 2, "cozum_bulma_orani": oran, "tam_uyumlu_cozum_orani": oran,
            "ortalama_kosul_uyum": oran, "cozulemezde_program_orani": 0.0, "celiski_tespit_orani": 1.0,
            "celiski_dogru_orani": 1.0, "ortalama_sure_sn": 2.0}


def test_sonuc_ozeti(tmp_path):
    assert islemler.sonuc_ozeti(tmp_path / "yok")["dosya_sayisi"] == 0
    for i, tam in enumerate([0.95, 1.0]):  # ortalama 0.975: rapor gibi 0.97 yazılmalı
        _yaz(tmp_path, f"y{i}.json", "yorumlama", "zincir", _yorumlama(tam))
    _yaz(tmp_path, "z.json", "senaryo", "zincir", _senaryo_ozeti(1.0), senaryolar=[
        {"id": "S1", "program_var": False}, {"id": "S5", "program_var": True, "gecerli": True}])
    _yaz(tmp_path, "s.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.0), senaryolar=[
        {"id": "S1", "program_var": True, "gecerli": False}, {"id": "S5", "program_var": True, "gecerli": False}])
    _yaz(tmp_path, "baska.json", "senaryo", "altin", _senaryo_ozeti(1.0), etiket="baska", senaryolar=[
        {"id": "S5", "program_var": True, "gecerli": True}])

    d = islemler.sonuc_ozeti(tmp_path)  # varsayılan etiket: faz3,faz4
    assert d["dosya_sayisi"] == 5 and d["etiketler"] == ["baska", "faz3"]
    assert d["programlar"]["zincir"] == {"kosu": 1, "senaryo": 2, "program": 1, "gecerli": 1}
    assert d["programlar"]["sadece_llm"] == {"kosu": 1, "senaryo": 2, "program": 2, "gecerli": 0}
    assert d["programlar"]["altin"]["kosu"] == 0
    satir = next(s for s in d["bolumler"][0]["satirlar"] if s["baslik"] == "Yorumlama tam eşleşme, öz-kontrol kapalı")
    hucre = satir["hucreler"]["m1"]
    assert hucre["n"] == 2 and hucre["ort_metin"] == "0.97" and hucre["metin"] == "0.97 ± 0.04"
    assert islemler.sonuc_ozeti(tmp_path, etiket=None)["programlar"]["altin"]["gecerli"] == 1


def test_deney_dokumu_yorumlama(tmp_path):
    def ornek(kimlik, tahmin):
        return {"id": kimlik, "istek": "Ahmet Hoca cuma gelemiyor", "zorluk": "kolay", "altin": [CUMA_H1],
                "tahmin": tahmin, "karsilastirma": {"tam_eslesme": tahmin == [CUMA_H1]}}

    pazartesi = {**CUMA_H1, "gunler": ["Pazartesi"]}
    for i, tahmin in enumerate([[CUMA_H1], [pazartesi], [pazartesi]]):
        _yaz(tmp_path, f"y{i}.json", "yorumlama", "zincir", _yorumlama(1.0),
             ornekler=[ornek("Y10", [CUMA_H1]), ornek("Y2", tahmin)])
    _yaz(tmp_path, "baska.json", "yorumlama", "zincir", _yorumlama(0.0), etiket="baska", ornekler=[ornek("Y2", [])])

    d = deneyler.deney_dokumu(tmp_path, "yorumlama")
    [sutun] = d["sutunlar"]
    assert (sutun["model"], sutun["kosu"], sutun["oz_kontrol"]) == ("m1", 3, False)
    assert [s["id"] for s in d["satirlar"]] == ["Y2", "Y10"]  # Y2 < Y10
    y2, y10 = (s["hucreler"][sutun["anahtar"]] for s in d["satirlar"])
    assert (y2["dogru"], y2["kosu"], y10["dogru"], y10["yanlislar"]) == (1, 3, 3, [])
    [yanlis] = y2["yanlislar"]  # iki koşuda aynı yanlış: bir kez, sayısıyla
    assert yanlis["kez"] == 2 and not yanlis["anlamca_dogru"] and [k["eslesti"] for k in yanlis["kosullar"]] == [False]
    assert "Pazartesi" in yanlis["kosullar"][0]["metin"] and "Cuma" in yanlis["eksik"][0]
    assert yanlis["hata_turleri"] and set(yanlis["hata_turleri"]) <= set(d["hata_adlari"])
    assert {s["set"]: s["kosu"] for s in d["setler"]} == {
        "yorumlama": 3, "yorumlama2": 0, "gelistirme": 0, "senaryo": 0, "senaryo2": 0}
    assert deneyler.deney_dokumu(tmp_path / "yok", "senaryo")["satirlar"] == []
    with pytest.raises(islemler.PanelHatasi, match="Bilinmeyen set"):
        deneyler.deney_dokumu(tmp_path, "uydurma")


def test_deney_dokumu_senaryo(tmp_path):
    def s5(uyumlu):
        return {"id": "S5", "cozulebilir": True, "program_var": True, "gecerli": uyumlu, "tam_uyumlu": uyumlu,
                "ek": {"durum": "cozuldu"}, "sure_sn": 2.0,
                "rapor": {"kosul_sonuclari": [True, uyumlu], "temel_ihlaller": [] if uyumlu else ["çakışma"] * 8}}

    def s1(**ek):
        return {"id": "S1", "cozulebilir": False, "beklenen_celiski": [0, 1], "program_var": False, "sure_sn": 1.0, **ek}

    zincir = [s1(ek={"durum": "cozumsuz"}, celiski={"dogru": dogru}) for dogru in (True, False)]
    _yaz(tmp_path, "s.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.0),
         senaryolar=[s1(ek={"cozum_yok_dedi": True}), s5(False)])
    for i, uyumlu in enumerate((True, False)):
        _yaz(tmp_path, f"z{i}.json", "senaryo", "zincir", _senaryo_ozeti(1.0), senaryolar=[s5(uyumlu), zincir[i]])

    d = deneyler.deney_dokumu(tmp_path, "senaryo")
    assert [(s["yontem"], s["kosu"]) for s in d["sutunlar"]] == [("zincir", 2), ("sadece_llm", 1)]
    z, llm = (s["anahtar"] for s in d["sutunlar"])
    celiskili, cozulebilir = d["satirlar"]
    assert (celiskili["id"], cozulebilir["id"]) == ("S1", "S5") and celiskili["beklenen_celiski"] == [0, 1]
    assert len(cozulebilir["istekler"]) == len(_senaryo("S5")["istekler"]) and cozulebilir["altin"]
    # Çözülebilir senaryoda doğru: tam uyumlu program. Çelişkilide doğru: "çözüm yok"; küme ayrıca sayılır.
    assert [cozulebilir["hucreler"][a]["dogru"] for a in (z, llm)] == [1, 0]
    assert [(celiskili["hucreler"][a]["dogru"], celiskili["hucreler"][a]["kume"]) for a in (z, llm)] == [(2, 1), (1, None)]
    bozuk = cozulebilir["hucreler"][z]["kosular"][1]
    assert (bozuk["ihlal_sayisi"], len(bozuk["ihlaller"]), bozuk["saglanan"], bozuk["kosul_sayisi"]) == (
        8, deneyler.EN_COK_IHLAL, 1, 2)


# --- LLM işleri (mock) -------------------------------------------------------------------------


def test_isteklerden_kosullar_ilerleme_bildirir():
    bolum = Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")
    cagrilar = []
    istemci = MockIstemci([json.dumps({"kosullar": [CUMA_H1]}), json.dumps({"kosullar": []})])
    kosullar, _, _ = isteklerden_kosullar(
        ["a", "b"], bolum, istemci, llm_kontrol=False,
        ilerleme=lambda sira, istek, yorum: cagrilar.append((sira, istek, yorum is None)),
    )
    assert cagrilar == [(0, "a", True), (0, "a", False), (1, "b", True), (1, "b", False)]
    assert len(kosullar) == 1


def test_planla_isi_cozulebilir(monkeypatch):
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _mock([json.dumps({"kosullar": [CUMA_H1]})]))
    is_ = islemler.Is("planla")
    s = islemler.planla_isi(is_, 1, ["Ahmet Hoca cuma gelemiyor"], "mock-model", llm_kontrol=False)
    assert s["cozum"]["durum"] == "cozuldu" and s["cozum"]["kosul_sonuclari"] == [True]
    assert s["kosullar"][0]["istek_no"] == 0 and s["kosullar"][0]["kosul"]["hedef_id"] == "H1"
    assert s["istek_bilgileri"][0]["kosul_sayisi"] == 1 and s["istek_bilgileri"][0]["llm_cagrisi"] == 1
    assert s["uzlasma"] is None and s["kiyas"] is None and s["kullanim"]["cagri_sayisi"] == 1
    adimlar = is_.sozluk()["adimlar"]
    assert [a["ad"] for a in adimlar] == ["Yorumlama", "İstek 1/1", "Çözücü"]
    assert all(a["durum"] == "bitti" and "_t" not in a for a in adimlar)


def test_planla_isi_celiskide_llm_uzlastirici(monkeypatch):
    yalniz_pzt = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1",
                        gunler=["Salı", "Çarşamba", "Perşembe", "Cuma"], saatler=None)
    max3 = _kosul(tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H1", max_saat=3)
    oneriler = [
        {"metin": "Salıyı açın.", "kosul_no": 1, "eylem": "degistir",
         "yeni_kosul": {**yalniz_pzt, "gunler": ["Çarşamba", "Perşembe", "Cuma"]}},
        {"metin": "Sınırı kaldırın.", "kosul_no": 2, "eylem": "kapat", "yeni_kosul": None},
    ]
    cevaplar = [json.dumps({"kosullar": [yalniz_pzt]}), json.dumps({"kosullar": [max3]}),
                json.dumps({"aciklama": "7 saat tek güne sığmıyor.", "oneriler": oneriler})]
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _mock(cevaplar))
    is_ = islemler.Is("planla")
    s = islemler.planla_isi(is_, 1, ["i1", "i2"], "m", llm_kontrol=False, kalite=False)
    assert s["cozum"]["durum"] == "cozumsuz" and s["cozum"]["celisen_kosullar"] == [0, 1]
    u = s["uzlasma"]
    assert (u["aciklama"], u["oneriler"], u["kaynak"]) == ("7 saat tek güne sığmıyor.", ["Salıyı açın.", "Sınırı kaldırın."], "llm")
    # Çözücü iki öneriyi de denedi: salıyı açmak yetmiyor (2 gün x 3 saat < 7), sınırı kaldırmak yetiyor
    assert [(d["eylem"], d["kosul"], d["durum"]) for d in u["degisiklikler"]] == [
        ("degistir", 0, "cozmuyor"), ("kapat", 1, "cozuyor")]
    yeni = u["degisiklikler"][0]["yeni_kosul"]
    assert yeni["kosul"]["gunler"] == ["Çarşamba", "Perşembe", "Cuma"] and "Ahmet" in yeni["aciklama"]
    adim = [a for a in is_.sozluk()["adimlar"] if a["ad"] == "Öneri denetimi"][0]
    assert adim["ayrinti"] == "2 öneriden 1 tanesi programı kuruyor" and adim["durum"] == "bitti"
    # Demo sayfası da çözücünün sonucunu gösterir
    sayfa = islemler.sayfa_html({"bolum": 1, "kosullar": [yalniz_pzt, max3], "kalite": False, "uzlasma": u})
    assert "✗ çözmüyor" in sayfa and "✓ çözüyor" in sayfa and "2 öneriden 1 tanesi" in sayfa


def test_ekle_isi_yalnizca_yeni_istegi_okur(monkeypatch):
    istemci = _mock([json.dumps({"kosullar": [CUMA_H1]})])
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: istemci)
    is_ = islemler.Is("ekle")
    s = islemler.ekle_isi(is_, 1, ["Ahmet Hoca cuma gelemiyor"], "mock-model", llm_kontrol=False)
    assert istemci.cagri_sayisi == 1 and s["kullanim"]["cagri_sayisi"] == 1
    assert [(k["istek_no"], k["kosul"]["hedef_id"]) for k in s["kosullar"]] == [(0, "H1")]
    assert s["istek_bilgileri"][0]["kosul_sayisi"] == 1 and s["istekler"] == ["Ahmet Hoca cuma gelemiyor"]
    # Programı bu iş kurmaz: arayüz koşulları elindekilere ekleyip coz_yukle'den ister
    assert "cozum" not in s and [a["ad"] for a in is_.sozluk()["adimlar"]] == ["Yorumlama", "İstek 1/1"]


def test_sayfa_ekrandaki_programi_verir(monkeypatch):
    """Sayfayı indir: koşullardan yeniden kurulan başka bir program değil, ekranda görünen."""
    gorulen = []
    monkeypatch.setattr("planlayici.demo.sayfa", lambda *a, **k: gorulen.append(a[3].program) or "")
    kosullar = _senaryo("S7")["beklenen_kosullar"]
    ekrandaki = coz(Bolum.yukle(KOK / "veriler" / "ornek_bolum.json"), kosullari_ayristir(kosullar), tohum=7).program
    govde = {"bolum": 1, "kosullar": kosullar, "kalite": True}
    islemler.sayfa_html({**govde, "atamalar": ekrandaki.model_dump()["atamalar"]})
    islemler.sayfa_html(govde)
    assert set(gorulen[0].atamalar) == set(ekrandaki.atamalar) != set(gorulen[1].atamalar)


def test_is_yoneticisi_hata_ve_mesgul():
    yonetici = islemler.IsYoneticisi()
    olay = threading.Event()

    def bekleyen(is_):
        is_.adim("Bekliyor")
        olay.wait(5)
        raise islemler.PanelHatasi("olmadı")

    is_ = yonetici.baslat("deneme", bekleyen)
    with pytest.raises(islemler.Mesgul):
        yonetici.baslat("ikinci", lambda i: {})
    olay.set()
    for _ in range(100):
        if not yonetici.calisiyor_mu():
            break
        time.sleep(0.02)
    d = yonetici.getir(is_.id).sozluk()
    assert d["durum"] == "hata" and d["hata"] == "olmadı" and d["adimlar"][0]["durum"] == "hata"
    assert yonetici.baslat("ucuncu", lambda i: {"tamam": True})  # kilit bırakıldı


# --- HTTP sunucusu -----------------------------------------------------------------------------


@pytest.fixture
def sunucu(tmp_path, monkeypatch):
    monkeypatch.setattr(islemler, "llm_durumu", lambda: {"ulasilabilir": False, "modeller": [], "yuklu": [], "hata": None})
    s = PanelSunucusu(("127.0.0.1", 0), tmp_path)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()
    s.server_close()


def _istek(adres, yol, govde=None, basliklar=None):
    veri = None if govde is None else (govde if isinstance(govde, bytes) else json.dumps(govde).encode("utf-8"))
    h = {"Content-Type": "application/json"} if govde is not None else {}
    h.update(basliklar or {})
    try:
        # Vekil sunucu (proxy) tanımlı bir bilgisayarda da testler bu bilgisayardaki sunucuya gitsin
        ac = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        with ac(urllib.request.Request(adres + yol, data=veri, headers=h), timeout=60) as y:
            return y.status, y.headers, y.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def _json(adres, yol, govde=None, basliklar=None):
    kod, _, govde = _istek(adres, yol, govde, basliklar)
    return kod, json.loads(govde.decode("utf-8"))


def _is_bekle(adres, is_id):
    for _ in range(200):
        is_ = _json(adres, f"/api/is/{is_id}")[1]
        if is_["durum"] != "calisiyor":
            break
        time.sleep(0.05)
    return is_


def test_sunucu_sayfalar_ve_veri(sunucu):
    kod, basliklar, govde = _istek(sunucu, "/")
    assert kod == 200 and "Ders Programı Planlayıcı" in govde.decode("utf-8")
    assert basliklar["Cache-Control"] == "no-store"
    for ad in ("/panel.css", "/panel.js", "/akis.js", "/program.js", "/baslangic.js", "/deney.js", "/sistem.js"):
        assert _istek(sunucu, ad)[0] == 200, ad
    kod, durum = _json(sunucu, "/api/durum")
    assert kod == 200 and [b["no"] for b in durum["bolumler"]] == [1, 2] and not durum["llm_isi_suruyor"]
    assert durum["suren_is"] is None and durum["model_gb"]["gemma4:12b"][1] > 8  # Sistem sekmesindeki bellek
    assert durum["ornek_istekler"] == {"1": list(islemler.ORNEK_ISTEKLER[1]), "2": []}
    assert len(_json(sunucu, "/api/senaryolar")[1]) == 14
    assert _json(sunucu, "/api/bolum/2")[1]["toplam_saat"] == 50
    assert _json(sunucu, "/api/sonuclar")[1]["dosya_sayisi"] == 0


def test_sunucu_hatalar(sunucu):
    assert _json(sunucu, "/api/yok")[0] == 404
    assert _json(sunucu, "/api/is/olmayan")[0] == 404
    kod, d = _json(sunucu, "/api/bolum/9")
    assert kod == 400 and "bölüm" in d["hata"].lower()
    kod, d = _json(sunucu, "/api/coz", {"bolum": 1, "kosullar": [{"tip": "uydurma"}]})
    assert kod == 400 and d["hata"].startswith("Koşul geçersiz")
    kod, _, _ = _istek(sunucu, "/api/coz", b"bolum=1", {"Content-Type": "text/plain"})
    assert kod == 400
    # Hata cevabı gövde okunmadan gönderilmez: yoksa bağlantı, cevap istemciye ulaşmadan kopabiliyor
    with socket.create_connection(("127.0.0.1", int(sunucu.rsplit(":", 1)[1])), timeout=0.3) as c:
        c.sendall(b"POST /api/coz HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: text/plain\r\nContent-Length: 7\r\n\r\n")
        with pytest.raises(TimeoutError):
            c.recv(1)
        c.settimeout(10)
        c.sendall(b"bolum=1")
        assert b" 400 " in c.recv(100)
    assert _json(sunucu, "/api/planla", {"bolum": 1, "istekler": ["  "]})[0] == 400
    # Başka adla gelen istek (DNS rebinding) reddedilir
    assert _istek(sunucu, "/api/senaryolar", basliklar={"Host": "kotu.example:80"})[0] == 403


def test_sunucu_coz_ve_sayfa(sunucu):
    kosullar = _senaryo("S7")["beklenen_kosullar"]
    kod, d = _json(sunucu, "/api/coz", {"bolum": 1, "kosullar": kosullar, "kalite": False})
    assert kod == 200 and d["cozum"]["durum"] == "cozuldu" and len(d["cozum"]["atamalar"]) == 40
    kod, d = _json(sunucu, "/api/kosul", {"bolum": 1, "kosul": CUMA_H1})
    assert kod == 200 and d["kosul"]["hedef_id"] == "H1"
    kod, basliklar, govde = _istek(sunucu, "/api/sayfa", {"bolum": 1, "kosullar": kosullar, "kalite": False,
                                                         "istekler": ["a"], "kip": "Deneme"})
    assert kod == 200 and "attachment" in basliklar["Content-Disposition"]
    html = govde.decode("utf-8")
    assert html.startswith("<!DOCTYPE html>") and "Deneme" in html and "BMT201" in html


def test_sunucu_onceki_program_ve_gevsetme(sunucu):
    kosullar = _senaryo("S7")["beklenen_kosullar"]
    atamalar = _json(sunucu, "/api/coz", {"bolum": 1, "kosullar": kosullar[:-1]})[1]["cozum"]["atamalar"]
    govde = {"bolum": 1, "kosullar": kosullar, "onceki": atamalar}
    kod, d = _json(sunucu, "/api/coz", govde)
    assert kod == 200 and d["degisim"]["korundu"] is True and d["degisim"]["kanitli"] is True
    kod, d = _json(sunucu, "/api/coz", {**govde, "koru": False})
    assert kod == 200 and d["degisim"]["korundu"] is False
    kod, d = _json(sunucu, "/api/coz", {**govde, "onceki": [{"ders_id": "MAT101"}]})
    assert kod == 400 and d["hata"].startswith("Önceki program okunamadı")

    celiskili = _senaryo("S4")["beklenen_kosullar"]
    kod, d = _json(sunucu, "/api/gevset", {"bolum": 1, "kosullar": celiskili, "celisen": [0, 1]})
    assert kod == 200 and [o["durum"] for o in d["oneriler"]] == ["cozuyor", "cozuyor"]
    assert _json(sunucu, "/api/gevset", {"bolum": 1, "kosullar": celiskili})[0] == 400  # celisen yok


def test_sunucu_ekle_isi(sunucu, monkeypatch):
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _mock([json.dumps({"kosullar": [CUMA_H1]})]))
    assert _json(sunucu, "/api/ekle", {"bolum": 1, "istekler": [" "]})[0] == 400
    kod, d = _json(sunucu, "/api/ekle", {"bolum": 1, "istekler": ["Ahmet Hoca cuma gelemiyor"], "llm_kontrol": False})
    assert kod == 202
    is_ = _is_bekle(sunucu, d["is"])
    assert (is_["durum"], is_["tur"]) == ("bitti", "ekle"), is_
    assert [k["kosul"]["hedef_id"] for k in is_["sonuc"]["kosullar"]] == ["H1"]


def test_sunucu_planla_isi(sunucu, monkeypatch):
    olay = threading.Event()

    def cevap(mesajlar, sema):
        olay.wait(10)
        return json.dumps({"kosullar": [CUMA_H1]})

    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _mock(cevap))
    govde = {"bolum": 1, "istekler": ["Ahmet Hoca cuma gelemiyor"], "model": "m", "llm_kontrol": False}
    kod, d = _json(sunucu, "/api/planla", govde)
    assert kod == 202
    assert _json(sunucu, "/api/planla", govde)[0] == 409  # aynı anda tek LLM işi
    assert _json(sunucu, "/api/durum")[1]["llm_isi_suruyor"] is True
    olay.set()
    is_ = _is_bekle(sunucu, d["is"])
    assert is_["durum"] == "bitti", is_
    assert is_["sonuc"]["cozum"]["durum"] == "cozuldu" and is_["sonuc"]["cozum"]["kosul_sonuclari"] == [True]


def test_sunucu_cagri_ayrintisi_ve_durdurma(sunucu, monkeypatch):
    olay = threading.Event()

    def cevap(mesajlar, sema):
        olay.wait(10)
        return json.dumps({"kosullar": [CUMA_H1]})

    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _mock(cevap))
    is_id = _json(sunucu, "/api/planla", {"bolum": 1, "istekler": ["", "Ahmet Hoca cuma gelemiyor", " ", "ikinci"]})[1]["is"]
    # Sayfa yenilenirse arayüz süren işe buradan döner
    assert _json(sunucu, "/api/durum")[1]["suren_is"] == is_id
    assert _json(sunucu, f"/api/is/{is_id}/durdur", {})[0] == 202
    assert _json(sunucu, f"/api/is/{is_id}")[1]["durduruluyor"] is True
    olay.set()
    is_ = _is_bekle(sunucu, is_id)
    assert is_["durum"] == "durduruldu" and is_["sonuc"] is None and len(is_["cagrilar"]) == 1
    assert is_["girdi"]["istekler"] == ["Ahmet Hoca cuma gelemiyor", "ikinci"]  # boş satırlar sayılmaz
    assert _json(sunucu, "/api/durum")[1]["suren_is"] is None

    kod, c = _json(sunucu, f"/api/is/{is_id}/cagri/1")
    assert kod == 200 and (c["ajan"], c["istek_no"], c["deneme"]) == ("ayristirici", 0, 1)
    assert "Ahmet Hoca cuma gelemiyor" in c["mesajlar"][-1]["content"]
    assert json.loads(c["cevap"]) == {"kosullar": [CUMA_H1]} and "kosullar" in c["sema"]["properties"]
    for yol in (f"/api/is/{is_id}/cagri/9", f"/api/is/{is_id}/cagri/x", f"/api/is/{is_id}/baska", "/api/is/yok/cagri/1"):
        assert _json(sunucu, yol)[0] == 404, yol
    assert _json(sunucu, "/api/is/yok/durdur", {})[0] == 404


def test_sunucu_istemler_deney_ve_kontrol(sunucu, monkeypatch, tmp_path):
    kod, istemler = _json(sunucu, "/api/istemler/2")
    assert kod == 200 and len(istemler) == 4 and all("EEM201" in i["istem"] for i in istemler)
    assert _json(sunucu, "/api/deney?set=senaryo2")[1]["satirlar"] == []
    assert _json(sunucu, "/api/deney?set=uydurma")[0] == 400
    kod, d = _json(sunucu, "/api/kontrol")
    assert kod == 200 and d["hata"] == 0 and any(b["baslik"].startswith("Çözücü") for b in d["bulgular"])
    assert _json(sunucu, "/api/sonuclar")[1]["klasor"] == str(tmp_path)
    # Ağdan bağlanan (--host 0.0.0.0) paneli kullanır ama bu bilgisayarın denetimini ve klasör yollarını göremez
    monkeypatch.setattr(PanelSunucusu, "finish_request",
                        lambda self, istek, adres: self.RequestHandlerClass(istek, ("192.168.1.20", adres[1]), self))
    kod, d = _json(sunucu, "/api/kontrol")
    assert kod == 403 and "bulgular" not in d and _json(sunucu, "/api/bolum/1")[0] == 200
    assert _json(sunucu, "/api/sonuclar")[1]["klasor"] == tmp_path.name
    assert tmp_path.name not in json.dumps(_json(sunucu, "/api/durum")[1])


def test_sunucu_kopan_baglanti_hata_dokmez(sunucu, monkeypatch, capsys):
    """Tarayıcı cevabı beklemeden bağlantıyı kapatırsa (F5) panel penceresine iz dökümü yazılmaz."""
    basladi, koptu = threading.Event(), threading.Event()

    def yavas(*_, **__):
        basladi.set()
        koptu.wait(10)
        return {"dolgu": "x" * 5_000_000}

    monkeypatch.setattr(islemler, "coz_yukle", yavas)
    with socket.create_connection(("127.0.0.1", int(sunucu.rsplit(":", 1)[1]))) as c:
        # SO_LINGER 0: kapanınca bağlantı sıfırlanır (RST)
        c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))
        c.sendall(b"POST /api/coz HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 11\r\n\r\n" + b'{"bolum":1}')
        assert basladi.wait(10)
    koptu.set()
    for t in threading.enumerate():
        if "process_request_thread" in t.name:
            t.join(10)
    assert capsys.readouterr().err == ""
