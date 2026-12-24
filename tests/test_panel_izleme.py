"""Panelin ajan kaydı, işi durdurma, kayıt hızında oynatma, altın etiketle kıyas ve arayüz dosyaları.

LLM yerine mock; HTTP uç noktalarının testleri tests/test_panel.py içinde.
"""

import json
import re
import threading
import time

import pytest

from planlayici.kosullar import kosullari_ayristir
from planlayici.llm.istemci import LLMBaglantiHatasi, MockIstemci
from planlayici.panel import islemler
from planlayici.panel.izleme import IptalEdildi, IzleyenIstemci, ajan_kimligi, cevap_ozeti
from planlayici.panel.sunucu import ARAYUZ, STATIK


def _kosul(**alanlar) -> dict:
    return {"zorunlu": True, "agirlik": 5, "kaynak_metin": "", **alanlar}


CUMA_H1 = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"], saatler=None)
# H1'in 7 saati var: yalnız pazartesi gelebilir ve günde en çok 3 saat; birlikte sağlanamaz
YALNIZ_PZT = _kosul(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1",
                    gunler=["Salı", "Çarşamba", "Perşembe", "Cuma"], saatler=None)
EN_COK_3 = _kosul(tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H1", max_saat=3)
ATAMA = {"ders_id": "BMT101", "gun": "Pazartesi", "saat": 9, "derslik_id": "D101"}


def _model(cevap) -> MockIstemci:
    istemci = MockIstemci(cevap)
    istemci.model = "mock-model"
    return istemci


def _celiskili_model(gorulen: list | None = None):
    """Dört ajanın da çağrıldığı sahte model: çelişen iki istek, bir uzlaşma önerisi, eksik bir program."""
    kosullar = iter([YALNIZ_PZT, EN_COK_3])

    def cevap(mesajlar, sema):
        ajan = ajan_kimligi(sema)
        if gorulen is not None:
            gorulen.append((ajan, json.loads(json.dumps(mesajlar)), sema))
        if ajan == "ayristirici":
            return json.dumps({"kosullar": [next(kosullar)]})
        return json.dumps({
            "dogrulayici": {"uygun": True, "sorunlar": []},
            "uzlastirici": {"aciklama": "Sığmıyor.", "oneriler": [
                {"metin": "Sınırı kaldırın.", "kosul_no": 2, "eylem": "kapat", "yeni_kosul": None}]},
            "sadece_llm": {"cozum_var": True, "aciklama": "", "atamalar": [ATAMA]},
        }[ajan])

    return cevap


def _bekle(is_: islemler.Is) -> dict:
    for _ in range(600):
        if is_.durum != "calisiyor":
            break
        time.sleep(0.02)
    return is_.sozluk()


# --- hangi ajan, ne cevap -----------------------------------------------------------------------


def test_her_ajanin_semasi_taninir():
    istemler = islemler.ajan_istemleri(1)
    assert [i["ajan"] for i in istemler] == ["ayristirici", "dogrulayici", "uzlastirici", "sadece_llm"]
    assert [ajan_kimligi(i["sema"]) for i in istemler] == [i["ajan"] for i in istemler]
    assert ajan_kimligi(None) == ajan_kimligi({"properties": {"baska": {}}}) == "diger"


@pytest.mark.parametrize("ajan, cevap, ozet, dikkat", [
    ("ayristirici", '{"kosullar": [{}, {}]}', "2 koşul", False),
    ("ayristirici", '[{}]', "1 koşul", False),
    ("ayristirici", '{"kosullar": []}', "0 koşul", True),
    ("dogrulayici", '{"uygun": true, "sorunlar": []}', "uygun", False),
    ("dogrulayici", '{"uygun": false, "sorunlar": ["gün eksik", "x"]}', "uygun değil: gün eksik", True),
    ("uzlastirici", '{"aciklama": "a", "oneriler": [{}, {}, {}]}', "3 öneri", False),
    ("sadece_llm", '{"cozum_var": true, "atamalar": [{}]}', "1 atama", False),
    ("sadece_llm", '{"cozum_var": false, "atamalar": []}', "“çözüm yok” dedi", False),
    ("ayristirici", "bilmiyorum", "cevapta JSON yok", True),
    ("diger", '{"a": 1}', "", False),
])
def test_cevap_ozeti(ajan, cevap, ozet, dikkat):
    assert cevap_ozeti(ajan, cevap) == (ozet, dikkat)


def test_gosterilen_istemler_modele_gidenlerle_ayni(monkeypatch):
    """Panelin "Nasıl çalışır" sekmesindeki istem ve şemalar, işlerde modele gidenlerin kendisidir."""
    gorulen = []
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _model(_celiskili_model(gorulen)))
    islemler.planla_isi(islemler.Is("planla"), 1, ["i1", "i2"], "m", kalite=False, kiyas=True)
    gosterilen = {i["ajan"]: i for i in islemler.ajan_istemleri(1)}
    assert {a for a, _, _ in gorulen} == set(gosterilen)
    for ajan, mesajlar, sema in gorulen:
        assert mesajlar[0] == {"role": "system", "content": gosterilen[ajan]["istem"]}
        assert sema == gosterilen[ajan]["sema"]


# --- çağrı kaydı ------------------------------------------------------------------------------------


def test_cagri_kaydi_istek_deneme_ve_tam_metin(monkeypatch):
    cevaplar = [json.dumps(c, ensure_ascii=False) for c in (
        {"kosullar": [CUMA_H1]}, {"uygun": False, "sorunlar": ["gün eksik"]},  # ilk istek: iki deneme
        {"kosullar": [CUMA_H1]}, {"uygun": True, "sorunlar": []},
        {"kosullar": [EN_COK_3]}, {"uygun": True, "sorunlar": []},             # ikinci istek: tek deneme
    )]
    sira, gorulen = iter(cevaplar), []

    def cevap(mesajlar, sema):
        gorulen.append(json.loads(json.dumps(mesajlar)))
        return next(sira)

    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _model(cevap))
    is_ = islemler.Is("planla")
    s = islemler.planla_isi(is_, 1, ["Ahmet Hoca cuma gelemiyor", "günde en çok 3"], "m", kalite=False)
    d = is_.sozluk()
    assert [(c["no"], c["ajan"], c["istek_no"], c["deneme"], c["ozet"], c["dikkat"]) for c in d["cagrilar"]] == [
        (1, "ayristirici", 0, 1, "1 koşul", False),
        (2, "dogrulayici", 0, 1, "uygun değil: gün eksik", True),
        (3, "ayristirici", 0, 2, "1 koşul", False),
        (4, "dogrulayici", 0, 2, "uygun", False),
        (5, "ayristirici", 1, 1, "1 koşul", False),
        (6, "dogrulayici", 1, 1, "uygun", False),
    ]
    assert all(c["durum"] == "bitti" and c["kayit_sure_sn"] is None for c in d["cagrilar"])
    # Sık sorulan özet küçük kalır: tam metinler yalnızca çağrı istenince gelir
    assert not any(k.startswith("_") or k in ("mesajlar", "cevap", "sema") for c in d["cagrilar"] for k in c)
    for no, (mesajlar, ham) in enumerate(zip(gorulen, cevaplar), 1):
        ayrinti = is_.cagri_ayrintisi(no)
        assert ayrinti["mesajlar"] == mesajlar and ayrinti["cevap"] == ham and ayrinti["sema"]["properties"]
    assert is_.cagri_ayrintisi(7) is None
    # İstek bitince çıkan koşullar hemen görünür; çözücü beklenmez
    istek = [a for a in d["adimlar"] if a["tur"] == "istek"][0]
    assert istek["kosullar"] == [{"aciklama": s["kosullar"][0]["aciklama"], "zorunlu": True, "agirlik": 5}]


def test_hatali_cagri_kayda_gecer(monkeypatch):
    def cevap(mesajlar, sema):
        raise LLMBaglantiHatasi("Sunucuya ulaşılamadı")

    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _model(cevap))
    is_ = islemler.IsYoneticisi().baslat("planla", lambda i: islemler.planla_isi(i, 1, ["a"], "m"))
    d = _bekle(is_)
    assert d["durum"] == "hata" and d["hata"] == "Sunucuya ulaşılamadı" and d["sonuc"] is None
    assert [(c["durum"], c["dikkat"], c["ozet"]) for c in d["cagrilar"]] == [("hata", True, "Sunucuya ulaşılamadı")]
    assert {a["durum"] for a in d["adimlar"]} == {"hata"}


# --- durdurma ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("kacinci", range(1, 7))
def test_durdurma_her_cagrida_gecerli(kacinci, monkeypatch):
    """Süren çağrı biter, sonraki yapılmaz; ajanların `except Exception` blokları durdurmayı yutmaz."""
    yonetici, model, sayac = islemler.IsYoneticisi(), _celiskili_model(), []

    def cevap(mesajlar, sema):
        sayac.append(ajan_kimligi(sema))
        if len(sayac) == kacinci:
            yonetici.suren().durdur()
            assert yonetici.suren().sozluk()["durduruluyor"]
        return model(mesajlar, sema)

    monkeypatch.setattr(islemler, "istemci_kur", lambda m: _model(cevap))
    d = _bekle(yonetici.baslat(
        "planla", lambda i: islemler.planla_isi(i, 1, ["i1", "i2"], "m", kalite=False, kiyas=True)))
    sira = ["ayristirici", "dogrulayici", "ayristirici", "dogrulayici", "uzlastirici", "sadece_llm"]
    assert sayac == sira[:kacinci]
    assert (d["durum"], d["durduruluyor"], d["sonuc"], d["hata"]) == ("durduruldu", False, None, None)
    assert "calisiyor" not in {x["durum"] for x in d["adimlar"] + d["cagrilar"]}
    assert not yonetici.calisiyor_mu() and yonetici.suren() is None


# --- kayıttan oynatma ------------------------------------------------------------------------------------


class _Oynatan(MockIstemci):
    oynatma = True
    son_kayit_suresi = 0.3


def test_kayit_hizinda_oynatma():
    is_ = islemler.Is("planla")

    def sure(istemci, **ek):
        t = time.monotonic()
        IzleyenIstemci(istemci, is_, **ek).sohbet([{"role": "user", "content": "a"}])
        return time.monotonic() - t

    assert sure(_Oynatan(["{}"])) < 0.25  # varsayılan: cevap anında
    assert sure(_Oynatan(["{}"]), kayit_hizinda=True) >= 0.29
    assert sure(MockIstemci(["{}"]), kayit_hizinda=True) < 0.25  # canlı istemciyi geciktirmez
    assert [c["kayit_sure_sn"] for c in is_.sozluk()["cagrilar"]] == [0.3, 0.3, None]
    # Uzun bir bekleme durdurmayla hemen kesilir
    uzun = _Oynatan(["{}"])
    uzun.son_kayit_suresi = 30
    threading.Timer(0.1, is_.durdur).start()
    t = time.monotonic()
    with pytest.raises(IptalEdildi):
        IzleyenIstemci(uzun, is_, kayit_hizinda=True).sohbet([])
    assert time.monotonic() - t < 5


def test_demo_kaydi_panelde_sureleriyle_oynar(monkeypatch):
    """Depodaki kayıt: örnek istekler LLM'siz çözülür ve her çağrının kaydedilirkenki süresi bilinir."""
    monkeypatch.setenv("LLM_KAYIT", "oynat")
    is_ = islemler.Is("planla")
    s = islemler.planla_isi(is_, 1, list(islemler.ORNEK_ISTEKLER[1]), None)
    assert s["cozum"]["durum"] == "cozuldu" and s["cozum"]["gecerli"]
    cagrilar = is_.sozluk()["cagrilar"]
    assert len(cagrilar) == s["kullanim"]["cagri_sayisi"] and all(c["kayit_sure_sn"] > 0 for c in cagrilar)


def test_demo_kaydinda_hazir_programa_istek_eklenir(monkeypatch):
    """Başlangıç ekranındaki "Program hazır, yeni istek geldi" kartı: kayıttan, uçtan uca."""
    monkeypatch.setenv("LLM_KAYIT", "oynat")
    betik = BETIKLER["baslangic.js"]
    kimlik, sira = re.search(r'ornek: 1, sonra: \["(\w+)", (\d+)\]', betik).groups()
    yeni_istek = next(s for s in islemler.senaryolar() if s["id"] == kimlik)["istekler"][int(sira)]
    ilk = islemler.planla_isi(islemler.Is("planla"), 1, list(islemler.ORNEK_ISTEKLER[1]), None)
    ek = islemler.ekle_isi(islemler.Is("ekle"), 1, [yeni_istek], None)
    kosullar = [k["kosul"] for k in ilk["kosullar"] + ek["kosullar"]]
    assert len(ek["kosullar"]) == 1 and len(kosullar) == len(ilk["kosullar"]) + 1
    s = islemler.coz_yukle(1, kosullar, onceki=ilk["cozum"]["atamalar"])
    assert s["cozum"]["gecerli"] and s["degisim"]["kanitli"]
    assert 1 <= s["degisim"]["saati_degisen_ders"] <= 4  # 14 dersin çoğu yerinde kalır


# --- altın etiketle kıyas, sonradan kıyas ---------------------------------------------------------------------


def test_altin_kiyasi():
    s = next(s for s in islemler.senaryolar() if s["id"] == "S7")
    altin = kosullari_ayristir(s["beklenen_kosullar"])
    tam = islemler.altin_kiyasi(1, s["istekler"], altin)
    assert tam["senaryo"] == "S7" and tam["tam_eslesme"] and tam["eslesen"] == [True] * 4 and tam["eksik"] == []
    # İlk koşul çıkmadı, ikincisi iki kez çıktı: fazlası eşleşmiş sayılmaz
    d = islemler.altin_kiyasi(1, s["istekler"], [*altin[1:], altin[1]])
    assert not d["tam_eslesme"] and d["eslesen"] == [True, True, True, False]
    assert len(d["eksik"]) == 1 and "Veri Yapıları" in d["eksik"][0]
    # Etiketi olmayan isteklerde kıyas yapılmaz
    assert islemler.altin_kiyasi(1, ["Başka bir istek"], altin) is None
    assert islemler.altin_kiyasi(2, s["istekler"], altin) is None


def test_kiyas_isi_sonradan(monkeypatch):
    cevap = json.dumps({"cozum_var": True, "aciklama": "", "atamalar": [ATAMA, {**ATAMA, "ders_id": "BMT201"}]})
    monkeypatch.setattr(islemler, "istemci_kur", lambda model: _model([cevap]))
    is_ = islemler.Is("kiyas")
    s = islemler.kiyas_isi(is_, 1, ["Ahmet Hoca cuma gelemiyor"], [CUMA_H1], "m")
    k = s["kiyas"]
    assert s["model"] == "mock-model" and not k["gecerli"] and not k["cozum_yok_dedi"]
    assert (k["atama_sayisi"], k["gereken_saat"]) == (2, 40) and k["temel_ihlaller"]
    assert [(a["tur"], a["durum"]) for a in is_.sozluk()["adimlar"]] == [("kiyas", "uyari")]
    assert [(c["ajan"], c["istek_no"]) for c in is_.sozluk()["cagrilar"]] == [("sadece_llm", None)]


# --- arayüz dosyaları (tarayıcısız denetim) --------------------------------------------------------------------


BETIKLER = {p.name: p.read_text(encoding="utf-8") for p in ARAYUZ.glob("*.js")}
SAYFA = (ARAYUZ / "index.html").read_text(encoding="utf-8")
STIL = (ARAYUZ / "panel.css").read_text(encoding="utf-8")


def test_arayuz_dosyalari_sunuluyor():
    yuklenen = re.findall(r'<script src="([^"]+)"', SAYFA) + re.findall(r'<link rel="stylesheet" href="([^"]+)"', SAYFA)
    assert {f"/{a.lstrip('/')}" for a in yuklenen} == {y for y in STATIK if y.endswith((".js", ".css"))}
    assert STATIK["/"] == STATIK["/index.html"]


def test_arayuz_internetsiz_calisir():
    """Panel internete çıkmaz: yazı tipi, betik ya da stil dışarıdan yüklenmez."""
    for ad, metin in {**BETIKLER, "index.html": SAYFA, "panel.css": STIL}.items():
        adresler = set(re.findall(r"https?://[^\s\"'`)<]+", metin)) - {"http://www.w3.org/2000/svg"}
        assert not {a for a in adresler if "localhost" not in a}, (ad, adresler)
        assert "@import" not in metin and not re.search(r"""(src|href)=["']//""", metin), ad


def test_arayuzde_aranan_ogeler_var():
    """Betiklerin kimliğiyle aradığı her öğe ya sayfadadır ya da betik onu kendisi kurar."""
    kimlikler = re.findall(r'\bid="([^"]+)"', SAYFA)
    assert len(kimlikler) == len(set(kimlikler))
    kurulan = {k for m in BETIKLER.values() for k in re.findall(r'\bid: "([^"]+)"', m)}
    for ad, metin in BETIKLER.items():
        aranan = set(re.findall(r'\$\("#([\w-]+)"\)', metin))
        assert not aranan - set(kimlikler) - kurulan, (ad, aranan - set(kimlikler) - kurulan)
    for hedef in re.findall(r'aria-(?:controls|labelledby)="([^"]+)"', SAYFA):
        assert hedef in kimlikler, hedef


def test_arayuzun_istedigi_uc_noktalar_var():
    sunucu = (ARAYUZ.parent / "sunucu.py").read_text(encoding="utf-8")
    for ad, metin in BETIKLER.items():
        for yol in set(re.findall(r'["`](/api/[a-z]+(?:/[a-z]+)?)', metin)):
            assert yol in sunucu, (ad, yol)


def test_ornek_istekler_tek_yerde():
    """Örnek istekler sunucudan gelir (islemler.ORNEK_ISTEKLER); kayıt da aynılarıyla yapılır."""
    for ad, metin in BETIKLER.items():
        assert not [i for i in islemler.ORNEK_ISTEKLER[1] if i in metin], ad
