"""Denetleyici, metrikler, çalıştırıcılar ve veri setleri (yorumlama, geliştirme, senaryolar) testleri."""

import difflib
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from planlayici.alan import Atama, Bolum, Program
from planlayici.degerlendirme.calistir import (
    YontemCiktisi,
    celiski_karsilastir,
    degerlendir_senaryolar,
    degerlendir_yorumlama,
    sonucu_kaydet,
)
from planlayici.degerlendirme.denetleyici import denetle, kosul_saglaniyor_mu
from planlayici.degerlendirme.metrikler import yorumlama_karsilastir, yorumlama_ozeti
from planlayici.kosullar import KOSUL_TIPLERI, kosullari_ayristir, referans_hatalari

KOK = Path(__file__).resolve().parents[1]
YORUMLAMA_SETI = KOK / "deneyler" / "yorumlama_seti.jsonl"
GELISTIRME_SETI = KOK / "deneyler" / "gelistirme_seti.jsonl"
SENARYOLAR = KOK / "deneyler" / "senaryolar.json"
# İkinci bölüm (genelleme): istemler bu bölümü ve setlerini hiç görmedi
IKINCI_VERI = KOK / "veriler" / "ikinci_bolum.json"
IKINCI_YORUMLAMA = KOK / "deneyler" / "ikinci_bolum" / "yorumlama_seti.jsonl"
IKINCI_SENARYOLAR = KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json"


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


@pytest.fixture(scope="module")
def bolum2() -> Bolum:
    return Bolum.yukle(IKINCI_VERI)


def A(ders, gun, saat, derslik="D101"):
    return Atama(ders_id=ders, gun=gun, saat=saat, derslik_id=derslik)


def P(*atamalar):
    return Program(atamalar=list(atamalar))


def tam_program(bolum) -> Program:
    """Tüm temel kuralları sağlayan, elle kurulmuş program: 40 dilimlik ızgara tek tek doldurulur
    (örnek bölümün toplam ders saati tam 40), hiçbir dilim iki kez kullanılmaz."""
    gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]
    atamalar = []
    n = 0
    for ders in bolum.dersler:
        derslik = bolum.uygun_derslikler(ders)[0].id
        for _ in range(ders.haftalik_saat):
            atamalar.append(A(ders.id, gunler[n // 8], 9 + n % 8, derslik))
            n += 1
    assert n <= 40
    return Program(atamalar=atamalar)


# --- Temel ihlaller ---------------------------------------------------------------


def test_tam_program_gecerli(bolum):
    rapor = denetle(bolum, tam_program(bolum), [])
    assert rapor.gecerli, rapor.temel_ihlaller
    assert rapor.kosul_uyum_orani == 1.0 and rapor.zorunlu_uyum_orani == 1.0
    assert rapor.model_dump()["gecerli"] is True


def _ihlal_var(rapor, parca):
    return any(parca in m for m in rapor.temel_ihlaller)


def _tamami_olmayan(bolum, atamalar):
    """Eksik saat ihlallerini umursamadan yalnızca belirli ihlali aramak için."""
    return denetle(bolum, Program(atamalar=atamalar), [])


def test_hoca_cakismasi(bolum):
    # BMT101 ve BMT201 ikisi de H3'ün dersi
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "D101"), A("BMT201", "Salı", 9, "AMFI")])
    assert _ihlal_var(r, "Hoca çakışması")
    assert not r.gecerli


def test_derslik_cakismasi(bolum):
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "D101"), A("MAT201", "Salı", 9, "D101")])
    assert _ihlal_var(r, "Derslik çakışması")


def test_grup_cakismasi(bolum):
    # BMT101 (H3) ve FIZ101 (H6), ikisi G1; farklı hoca ve derslik
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "D101"), A("FIZ101", "Salı", 9, "AMFI")])
    assert _ihlal_var(r, "Grup çakışması")
    assert not _ihlal_var(r, "Hoca çakışması")
    assert not _ihlal_var(r, "Derslik çakışması")


def test_derslik_tur_uygunsuz(bolum):
    # sınıf dersi laboratuvarda
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "LAB1")])
    assert _ihlal_var(r, "Derslik uygunsuz")
    # lab dersi sınıfta
    r = _tamami_olmayan(bolum, [A("BMT103", "Salı", 9, "D101")])
    assert _ihlal_var(r, "Derslik uygunsuz")


def test_derslik_kapasite_uygunsuz(bolum):
    # 2. sınıf (55 kişi) D-102'ye (50) sığmaz
    r = _tamami_olmayan(bolum, [A("BMT201", "Salı", 9, "D102")])
    assert _ihlal_var(r, "Derslik uygunsuz")


def test_eksik_ve_fazla_saat(bolum):
    tam = tam_program(bolum)
    # Bir atamayı çıkar → eksik
    eksik = Program(atamalar=tam.atamalar[1:])
    r = denetle(bolum, eksik, [])
    assert _ihlal_var(r, "Eksik ders saati")
    # Fazladan bir dilim ekle → fazla
    ilk = tam.atamalar[0]
    ders = bolum.ders(ilk.ders_id)
    kullanilmayan = next(
        s for s in range(9, 17) if (ilk.gun, s) not in {(a.gun, a.saat) for a in tam.atamalar if a.ders_id == ilk.ders_id}
    )
    fazla = Program(atamalar=[*tam.atamalar, A(ilk.ders_id, ilk.gun, kullanilmayan, ilk.derslik_id)])
    r = denetle(bolum, fazla, [])
    assert _ihlal_var(r, "Fazla ders saati") or ders.haftalik_saat  # çakışma da çıkabilir
    assert _ihlal_var(r, "Fazla ders saati")


def test_bilinmeyen_id(bolum):
    r = _tamami_olmayan(bolum, [A("XXX999", "Salı", 9, "D101")])
    assert _ihlal_var(r, "Bilinmeyen ders id")
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "ZZZ")])
    assert _ihlal_var(r, "Bilinmeyen derslik id")


def test_ayni_ders_ayni_dilimde_iki_kez(bolum):
    r = _tamami_olmayan(bolum, [A("BMT101", "Salı", 9, "D101"), A("BMT101", "Salı", 9, "AMFI")])
    assert _ihlal_var(r, "Aynı ders aynı dilimde")
    # Tekrar, ayrıca sahte hoca/grup/derslik çakışması üretmemeli
    assert not _ihlal_var(r, "Hoca çakışması") and not _ihlal_var(r, "Grup çakışması")


def test_program_none(bolum):
    kosullar = kosullari_ayristir(
        [
            {"tip": "bos_gun", "hedef_turu": "hoca", "hedef_id": "H1", "zorunlu": True},
            {"tip": "bos_gun", "hedef_turu": "hoca", "hedef_id": "H2", "zorunlu": False},
        ]
    )
    r = denetle(bolum, None, kosullar)
    assert not r.gecerli
    assert r.kosul_sonuclari == [False, False]
    assert r.zorunlu_uyum_orani == 0.0 and r.tercih_uyum_orani == 0.0 and r.kosul_uyum_orani == 0.0
    assert denetle(bolum, None, []).kosul_uyum_orani == 1.0


# --- 7 koşul tipi: sağlanan / sağlanmayan -------------------------------------------


def K(**kw):
    return kosullari_ayristir([kw])[0]


def test_zaman_yasak(bolum):
    k = K(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"], saatler=None)
    # H1: MAT101, MAT201
    assert kosul_saglaniyor_mu(k, bolum, P(A("MAT101", "Salı", 9), A("MAT201", "Çarşamba", 9)))
    assert not kosul_saglaniyor_mu(k, bolum, P(A("MAT101", "Cuma", 9)))
    # saat daraltması: yalnızca sabah yasak
    k2 = K(tip="zaman_yasak", hedef_turu="ders", hedef_id="MAT101", gunler=None, saatler=[9, 10, 11, 12])
    assert kosul_saglaniyor_mu(k2, bolum, P(A("MAT101", "Cuma", 13)))
    assert not kosul_saglaniyor_mu(k2, bolum, P(A("MAT101", "Cuma", 12)))
    # grup hedefi: G1'in dersi
    k3 = K(tip="zaman_yasak", hedef_turu="grup", hedef_id="G1", gunler=["Salı"], saatler=None)
    assert not kosul_saglaniyor_mu(k3, bolum, P(A("FIZ101", "Salı", 10)))
    assert kosul_saglaniyor_mu(k3, bolum, P(A("BMT201", "Salı", 10)))  # G2 dersi


def test_zaman_zorunlu(bolum):
    k = K(tip="zaman_zorunlu", hedef_turu="ders", hedef_id="BMT307", gunler=["Perşembe"], saatler=None)
    assert kosul_saglaniyor_mu(k, bolum, P(A("BMT307", "Perşembe", 9), A("BMT307", "Perşembe", 14)))
    assert not kosul_saglaniyor_mu(k, bolum, P(A("BMT307", "Perşembe", 9), A("BMT307", "Cuma", 9)))
    k2 = K(tip="zaman_zorunlu", hedef_turu="hoca", hedef_id="H6", gunler=None, saatler=[9, 10, 11, 12])
    assert kosul_saglaniyor_mu(k2, bolum, P(A("FIZ101", "Salı", 9), A("BMT207", "Cuma", 12)))
    assert not kosul_saglaniyor_mu(k2, bolum, P(A("FIZ101", "Salı", 13)))


def test_ders_blok(bolum):
    k = K(tip="ders_blok", ders_id="BMT301", blok_uzunlugu=2)  # 4 saat → 2+2
    iki_iki = P(
        A("BMT301", "Pazartesi", 9), A("BMT301", "Pazartesi", 10),
        A("BMT301", "Çarşamba", 13), A("BMT301", "Çarşamba", 14),
    )
    assert kosul_saglaniyor_mu(k, bolum, iki_iki)
    # ardışık değil
    assert not kosul_saglaniyor_mu(
        k, bolum, P(A("BMT301", "Pazartesi", 9), A("BMT301", "Pazartesi", 11),
                    A("BMT301", "Çarşamba", 13), A("BMT301", "Çarşamba", 14)),
    )
    # günlük uzunluk blok uzunluğuna eşit değil (3+1)
    assert not kosul_saglaniyor_mu(
        k, bolum, P(A("BMT301", "Pazartesi", 9), A("BMT301", "Pazartesi", 10), A("BMT301", "Pazartesi", 11),
                    A("BMT301", "Çarşamba", 13)),
    )


def test_ders_derslik(bolum):
    k = K(tip="ders_derslik", ders_id="BMT201", derslik_id="D101")
    assert kosul_saglaniyor_mu(k, bolum, P(A("BMT201", "Salı", 9, "D101"), A("BMT201", "Salı", 10, "D101")))
    assert not kosul_saglaniyor_mu(k, bolum, P(A("BMT201", "Salı", 9, "D101"), A("BMT201", "Salı", 10, "AMFI")))


def test_gunluk_max_saat(bolum):
    k = K(tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H1", max_saat=3)
    # H1: MAT101 + MAT201 aynı gün toplam 4 saat → ihlal
    assert not kosul_saglaniyor_mu(
        k, bolum, P(A("MAT101", "Salı", 9), A("MAT101", "Salı", 10), A("MAT201", "Salı", 11), A("MAT201", "Salı", 12)),
    )
    assert kosul_saglaniyor_mu(
        k, bolum, P(A("MAT101", "Salı", 9), A("MAT101", "Salı", 10), A("MAT201", "Çarşamba", 11), A("MAT201", "Çarşamba", 12)),
    )
    kg = K(tip="gunluk_max_saat", hedef_turu="grup", hedef_id="G1", max_saat=2)
    assert not kosul_saglaniyor_mu(kg, bolum, P(A("MAT101", "Salı", 9), A("FIZ101", "Salı", 10), A("BMT101", "Salı", 11)))
    assert kosul_saglaniyor_mu(kg, bolum, P(A("MAT101", "Salı", 9), A("FIZ101", "Salı", 10)))


def test_bos_gun(bolum):
    k = K(tip="bos_gun", hedef_turu="hoca", hedef_id="H1")
    dolu = P(*[A("MAT101", g, 9) for g in ("Pazartesi", "Salı", "Çarşamba", "Perşembe")],
             A("MAT201", "Cuma", 9))
    assert not kosul_saglaniyor_mu(k, bolum, dolu)
    assert kosul_saglaniyor_mu(k, bolum, P(A("MAT101", "Salı", 9), A("MAT201", "Salı", 10)))
    # Başka hocanın dersi hedefi etkilemez
    assert kosul_saglaniyor_mu(k, bolum, P(*[A("BMT101", g, 9) for g in ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma")]))


def test_ayni_gun_olmasin(bolum):
    k = K(tip="ayni_gun_olmasin", ders_idler=["BMT303", "BMT305", "BMT307"])
    assert kosul_saglaniyor_mu(k, bolum, P(A("BMT303", "Salı", 9), A("BMT305", "Çarşamba", 9), A("BMT307", "Cuma", 9)))
    assert not kosul_saglaniyor_mu(k, bolum, P(A("BMT303", "Salı", 9), A("BMT305", "Çarşamba", 9), A("BMT307", "Salı", 13)))


def test_oranlar_zorunlu_tercih(bolum):
    kosullar = kosullari_ayristir(
        [
            {"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Cuma"], "saatler": None},
            {"tip": "ders_derslik", "ders_id": "BMT201", "derslik_id": "AMFI", "zorunlu": True},
            {"tip": "bos_gun", "hedef_turu": "hoca", "hedef_id": "H1", "zorunlu": False},
        ]
    )
    p = P(A("MAT101", "Salı", 9, "AMFI"), A("BMT201", "Salı", 12, "D101"))
    r = denetle(bolum, p, kosullar)
    assert r.kosul_sonuclari == [True, False, True]
    assert r.zorunlu_uyum_orani == 0.5
    assert r.tercih_uyum_orani == 1.0
    assert r.kosul_uyum_orani == pytest.approx(2 / 3)


# --- Metrikler ----------------------------------------------------------------------


def _zy(hedef="H1", gunler=("Cuma",), saatler=None, zorunlu=True):
    return K(tip="zaman_yasak", hedef_turu="hoca", hedef_id=hedef, gunler=list(gunler), saatler=saatler, zorunlu=zorunlu)


def test_karsilastir_tam_ve_bos():
    r = yorumlama_karsilastir([_zy()], [_zy()])
    assert r["tam_eslesme"] and r["f1"] == 1.0 and r["tp"] == 1
    r = yorumlama_karsilastir([], [])
    assert r["tam_eslesme"] and r["f1"] == 1.0
    r = yorumlama_karsilastir([], [_zy()])
    assert not r["tam_eslesme"] and r["recall"] == 0.0 and r["f1"] == 0.0 and r["fn"] == 1


def test_karsilastir_kismi_ve_tani():
    altin = [_zy("H1"), _zy("H2")]
    tahmin = [_zy("H1"), _zy("H3")]
    r = yorumlama_karsilastir(tahmin, altin)
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 1)
    assert r["precision"] == 0.5 and r["recall"] == 0.5 and r["f1"] == 0.5
    assert not r["tam_eslesme"]
    # Gün farkı: tip+hedef eşleşir, tam eşleşme olmaz
    r = yorumlama_karsilastir([_zy("H1", ("Salı",))], [_zy("H1", ("Cuma",))])
    assert r["tp"] == 0 and r["tip_ve_hedef_eslesen"] == 1
    # kaynak_metin/agirlik ve liste sırası eşleşmeyi bozmaz
    a = K(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Salı", "Cuma"], saatler=None, agirlik=9, kaynak_metin="x")
    b = K(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Cuma", "Salı"], saatler=None)
    assert yorumlama_karsilastir([a], [b])["tam_eslesme"]
    # çoklu küme: tekrar eden tahmin fazladan sayılır
    r = yorumlama_karsilastir([_zy(), _zy()], [_zy()])
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 0)


def test_ozet_ve_zorluk_kirilimi():
    s1 = {"zorluk": "kolay", "karsilastirma": yorumlama_karsilastir([_zy()], [_zy()])}
    s2 = {"zorluk": "zor", "karsilastirma": yorumlama_karsilastir([_zy("H2")], [_zy("H1"), _zy("H3")])}
    ozet = yorumlama_ozeti([s1, s2])
    assert ozet["ornek_sayisi"] == 2
    assert ozet["tam_eslesme_orani"] == 0.5
    # tp=1, fp=1, fn=2 → p=0.5, r=1/3
    assert ozet["mikro_precision"] == 0.5
    assert ozet["mikro_recall"] == pytest.approx(1 / 3)
    assert ozet["zorluga_gore"]["kolay"]["mikro_f1"] == 1.0
    assert ozet["zorluga_gore"]["zor"]["tam_eslesme_orani"] == 0.0
    assert ozet["zorluga_gore"]["zor"]["tip_ve_hedef_eslesen"] == 0


# --- Çalıştırıcılar --------------------------------------------------------------------


def test_degerlendir_yorumlama_hata_ve_kusursuz(tmp_path):
    set_yolu = tmp_path / "set.jsonl"
    ornek = {"id": "T1", "istek": "Ahmet Hoca cuma gelemiyor.", "zorluk": "kolay",
             "beklenen": [{"tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H1", "gunler": ["Cuma"], "saatler": None}]}
    set_yolu.write_text(json.dumps(ornek, ensure_ascii=False) + "\n\n", encoding="utf-8")
    kusursuz = degerlendir_yorumlama(set_yolu, lambda istek: kosullari_ayristir(ornek["beklenen"]))
    assert kusursuz["ozet"]["tam_eslesme_orani"] == 1.0

    def bozuk(istek):
        raise RuntimeError("patladı")

    sonuc = degerlendir_yorumlama(set_yolu, bozuk)
    o = sonuc["ornekler"][0]
    assert o["tahmin"] == [] and "patladı" in o["hata"]
    assert o["karsilastirma"]["fn"] == 1
    assert sonuc["ozet"]["hatali_ornek_sayisi"] == 1


def test_degerlendir_senaryolar_none_program_ve_kaydet(bolum, tmp_path, monkeypatch):
    sonuc = degerlendir_senaryolar(SENARYOLAR, bolum, lambda istekler: (None, []))
    ozet = sonuc["ozet"]
    assert ozet["cozum_bulma_orani"] == 0.0
    assert ozet["cozulemezde_program_orani"] == 0.0
    assert ozet["senaryo_sayisi"] == 8

    # ALTIN koşullara göre denetlenir: yöntemin koşul listesi sonucu etkilemez
    sonuc = degerlendir_senaryolar(SENARYOLAR, bolum, lambda istekler: (tam_program(bolum), []))
    assert all(s["gecerli"] for s in sonuc["senaryolar"])

    import planlayici.degerlendirme.calistir as c

    monkeypatch.setattr(c, "SONUC_KLASORU", tmp_path / "sonuclar")
    yol = sonucu_kaydet({"ad": "çalışma"}, "deneme")
    assert yol.parent == tmp_path / "sonuclar" and yol.name.startswith("deneme_")
    assert json.loads(yol.read_text(encoding="utf-8")) == {"ad": "çalışma"}
    assert "çalışma" in yol.read_text(encoding="utf-8")  # ensure_ascii=False
    # Aynı saniyede ikinci kayıt öncekinin üzerine yazmaz
    yol2 = sonucu_kaydet({"ad": "ikinci"}, "deneme")
    assert yol2 != yol and json.loads(yol.read_text(encoding="utf-8")) == {"ad": "çalışma"}


# --- Çelişki tespiti metriği ---------------------------------------------------------------


def _senaryo(id_):
    return next(s for s in json.loads(SENARYOLAR.read_text(encoding="utf-8")) if s["id"] == id_)


def test_celiski_karsilastir():
    altin = kosullari_ayristir(_senaryo("S1")["beklenen_kosullar"])  # beklenen çelişki [0, 1]
    # Sıra ve kaynak_metin farkı önemli değil
    bulunan = [altin[1].model_copy(update={"kaynak_metin": "x"}), altin[0]]
    r = celiski_karsilastir(bulunan, altin, [0, 1])
    assert r == {"bildirdi": True, "altin_indeksleri": [0, 1], "eslesmeyen": 0, "dogru": True}
    # Eksik küme ve yanlış yorumlanmış koşul
    assert not celiski_karsilastir([altin[0]], altin, [0, 1])["dogru"]
    yanlis = altin[0].model_copy(update={"hedef_id": "H3"})
    r = celiski_karsilastir([yanlis, altin[1]], altin, [0, 1])
    assert r["eslesmeyen"] == 1 and r["altin_indeksleri"] == [1] and not r["dogru"]
    # Çözülebilir senaryoda hiç bildirmemek doğrudur; yöntem çelişki bildirmiyorsa None
    assert celiski_karsilastir([], altin, [])["dogru"]
    assert celiski_karsilastir(None, altin, [0, 1]) is None


def test_senaryo_celiski_metrikleri(bolum):
    def kusursuz(istekler):
        sen = next(s for s in json.loads(SENARYOLAR.read_text(encoding="utf-8")) if s["istekler"] == istekler)
        altin = kosullari_ayristir(sen["beklenen_kosullar"])
        if sen["cozulebilir"]:
            return YontemCiktisi(tam_program(bolum), altin, celisen_kosullar=[])
        return YontemCiktisi(None, altin, [altin[i] for i in sen["beklenen_celiski"]], "Çelişki var.")

    ozet = degerlendir_senaryolar(SENARYOLAR, bolum, kusursuz)["ozet"]
    assert ozet["celiski_tespit_orani"] == 1.0 and ozet["celiski_dogru_orani"] == 1.0
    assert ozet["cozulemezde_program_orani"] == 0.0

    def hic_bildirmez(istekler):
        return YontemCiktisi(None, [], celisen_kosullar=[])

    ozet = degerlendir_senaryolar(SENARYOLAR, bolum, hic_bildirmez)["ozet"]
    assert ozet["celiski_tespit_orani"] == 0.0 and ozet["celiski_dogru_orani"] == 0.0
    # Çelişki bildirmeyen yöntem (tuple dönen, ör. sadece LLM) metriğe katılmaz
    ozet = degerlendir_senaryolar(SENARYOLAR, bolum, lambda istekler: (None, []))["ozet"]
    assert ozet["celiski_tespit_orani"] is None and ozet["celiski_dogru_orani"] is None


def test_yorumlama_ek_bilgi_ve_dogrulama_ozeti(tmp_path):
    set_yolu = tmp_path / "set.jsonl"
    ornekler = [
        {"id": f"T{i}", "istek": f"istek {i}", "zorluk": "kolay",
         "beklenen": [{"tip": "bos_gun", "hedef_turu": "hoca", "hedef_id": "H1"}]}
        for i in (1, 2)
    ]
    set_yolu.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in ornekler), encoding="utf-8")
    denemeler = {"istek 1": (1, True), "istek 2": (3, False)}

    def yorumlayici(istek):
        n, gecerli = denemeler[istek]
        return kosullari_ayristir(ornekler[0]["beklenen"]), {"deneme_sayisi": n, "gecerli": gecerli}

    sonuc = degerlendir_yorumlama(set_yolu, yorumlayici)
    assert sonuc["ornekler"][1]["ek"] == {"deneme_sayisi": 3, "gecerli": False}
    assert sonuc["ozet"]["dogrulama"] == {
        "ortalama_deneme": 2.0, "ilk_denemede_gecerli_orani": 0.5, "gecersiz_kalan_sayisi": 1,
    }
    assert sonuc["ozet"]["tam_eslesme_orani"] == 1.0


# --- Deney komutu (uçtan uca) ---------------------------------------------------------------


def _deney_calistir(monkeypatch, tmp_path, *argumanlar) -> dict:
    import planlayici.degerlendirme.calistir as c
    from planlayici.degerlendirme.__main__ import main

    monkeypatch.setattr(c, "SONUC_KLASORU", tmp_path)
    monkeypatch.setattr("sys.argv", ["planlayici.degerlendirme", *argumanlar])
    main()
    dosyalar = sorted(tmp_path.glob("*.json"))
    assert len(dosyalar) == 1
    return json.loads(dosyalar[0].read_text(encoding="utf-8"))


def test_deney_komutu_altin_celiskileri_dogrular(monkeypatch, tmp_path):
    sonuc = _deney_calistir(monkeypatch, tmp_path, "--set", "senaryo", "--yontem", "altin", "--etiket", "ilk deneme")
    ozet = sonuc["ozet"]
    assert ozet["cozum_bulma_orani"] == 1.0 and ozet["cozulemezde_program_orani"] == 0.0
    # Senaryo etiketlerindeki çelişki kümeleri çözücünün bulduğu minimal kümelerle aynı
    assert ozet["celiski_tespit_orani"] == 1.0 and ozet["celiski_dogru_orani"] == 1.0
    ortam = sonuc["ortam"]
    assert ortam["llm"] is None and len(ortam["istem_surumu"]) == 10
    assert sonuc["ayarlar"]["etiket"] == "ilk deneme"
    assert Path(sonuc["ayarlar"]["veri"]).name == "ornek_bolum.json"
    assert next(tmp_path.glob("*.json")).name.startswith("senaryo_altin_ilk-deneme_")


def test_deney_komutu_ikinci_bolum_altin(monkeypatch, tmp_path):
    """senaryo2 kendi bölüm verisiyle koşulur; etiketlerdeki çelişki kümeleri çözücüyle tutarlı."""
    sonuc = _deney_calistir(monkeypatch, tmp_path, "--set", "senaryo2", "--yontem", "altin")
    assert Path(sonuc["ayarlar"]["veri"]).name == "ikinci_bolum.json"
    ozet = sonuc["ozet"]
    assert ozet["senaryo_sayisi"] == 6
    assert ozet["cozum_bulma_orani"] == 1.0 and ozet["tam_uyumlu_cozum_orani"] == 1.0
    assert ozet["cozulemezde_program_orani"] == 0.0
    assert ozet["celiski_tespit_orani"] == 1.0 and ozet["celiski_dogru_orani"] == 1.0


@pytest.mark.parametrize("set_adi", ["yorumlama", "gelistirme", "yorumlama2"])
def test_deney_komutu_zincir_mock(monkeypatch, tmp_path, set_adi):
    monkeypatch.setenv("LLM_SAGLAYICI", "mock")  # mock LLM her isteğe boş koşul listesi döner
    sonuc = _deney_calistir(monkeypatch, tmp_path, "--set", set_adi, "--yontem", "zincir", "--sinir", "3")
    assert next(tmp_path.glob("*.json")).name.startswith(f"{set_adi}_zincir_")
    assert sonuc["ayarlar"]["set"] == set_adi
    beklenen_veri = "ikinci_bolum.json" if set_adi == "yorumlama2" else "ornek_bolum.json"
    assert Path(sonuc["ayarlar"]["veri"]).name == beklenen_veri
    assert sonuc["ozet"]["ornek_sayisi"] == 3
    assert sonuc["ozet"]["dogrulama"]["ortalama_deneme"] == 1.0
    assert sonuc["ornekler"][0]["ek"]["gecerli"] is True
    assert sonuc["ortam"]["llm"] == {"saglayici": "mock"}
    assert sonuc["ortam"]["llm_kullanim"]["cagri_sayisi"] == 6  # istek başına ayrıştırıcı + doğrulayıcı
    assert sonuc["ayarlar"]["tekrar"] == 1 and sonuc["ayarlar"]["tekrar_no"] == 1


def test_deney_komutu_tekrar(monkeypatch, tmp_path):
    """--tekrar N: N ayrı sonuç dosyası; LLM sayaçları her koşuda sıfırdan başlar."""
    import planlayici.degerlendirme.calistir as c
    from planlayici.degerlendirme.__main__ import main

    monkeypatch.setattr(c, "SONUC_KLASORU", tmp_path)
    monkeypatch.setenv("LLM_SAGLAYICI", "mock")
    monkeypatch.setattr(
        "sys.argv",
        ["planlayici.degerlendirme", "--set", "yorumlama", "--yontem", "zincir", "--sinir", "2",
         "--tekrar", "2", "--etiket", "faz3"],
    )
    main()
    kayitlar = [json.loads(d.read_text(encoding="utf-8")) for d in sorted(tmp_path.glob("*.json"))]
    assert len(kayitlar) == 2
    assert sorted(k["ayarlar"]["tekrar_no"] for k in kayitlar) == [1, 2]
    assert all(k["ayarlar"]["tekrar"] == 2 and k["ayarlar"]["etiket"] == "faz3" for k in kayitlar)
    assert [k["ortam"]["llm_kullanim"]["cagri_sayisi"] for k in kayitlar] == [4, 4]


def test_deney_komutu_tekrar_en_az_bir(monkeypatch):
    from planlayici.degerlendirme.__main__ import main

    monkeypatch.setattr(
        "sys.argv", ["planlayici.degerlendirme", "--set", "senaryo", "--yontem", "altin", "--tekrar", "0"]
    )
    with pytest.raises(SystemExit):
        main()


# --- Veri setleri -------------------------------------------------------------------------


def _yorumlama_kayitlari(yol: Path = YORUMLAMA_SETI):
    return [json.loads(s) for s in yol.read_text(encoding="utf-8").splitlines() if s.strip()]


def _normal(metin: str) -> str:
    return re.sub(r"\W+", " ", metin.lower()).strip()


@pytest.mark.parametrize("yol", [YORUMLAMA_SETI, GELISTIRME_SETI], ids=["test", "gelistirme"])
def test_yorumlama_seti_gecerli(bolum, yol):
    kayitlar = _yorumlama_kayitlari(yol)
    assert len(kayitlar) == 40
    assert len({k["id"] for k in kayitlar}) == 40
    tipler = Counter()
    for k in kayitlar:
        assert k["zorluk"] in ("kolay", "orta", "zor")
        assert k["istek"].strip()
        kosullar = kosullari_ayristir(k["beklenen"])
        assert kosullar, k["id"]
        for kosul in kosullar:
            assert referans_hatalari(kosul, bolum) == [], (k["id"], referans_hatalari(kosul, bolum))
            tipler[kosul.tip] += 1
    for tip in KOSUL_TIPLERI:
        assert tipler[tip] >= 3, (tip, tipler)


def test_gelistirme_seti_test_setinden_ayri():
    """İstemler geliştirme setine bakılarak ayarlanır. Set test cümlelerinin kopyası ya da yakın
    benzeri olursa ayar test setine sızar ve test skoru iyimser çıkar."""
    test = _yorumlama_kayitlari()
    gelistirme = _yorumlama_kayitlari(GELISTIRME_SETI)
    assert not {k["id"] for k in test} & {k["id"] for k in gelistirme}
    for g in gelistirme:
        for t in test:
            oran = difflib.SequenceMatcher(None, _normal(g["istek"]), _normal(t["istek"])).ratio()
            assert oran < 0.8, (g["id"], t["id"], oran)


def _set_istekleri(yorumlama_yollari, senaryo_yolu) -> list[tuple[str, str]]:
    istekler = [(k["id"], k["istek"]) for yol in yorumlama_yollari for k in _yorumlama_kayitlari(yol)]
    istekler += [(s["id"], i) for s in json.loads(senaryo_yolu.read_text(encoding="utf-8")) for i in s["istekler"]]
    return istekler


def test_istemlerde_set_cumlesi_yok(bolum, bolum2):
    """Test, geliştirme ve senaryo setlerindeki istekler istemlere örnek olarak girmemeli: girerse
    o örnekler ezberden doğru çıkar ve ölçüm iyimser olur. Dört ve daha uzun kelimelik her yan
    cümle, bütün sistem istemlerinde aranır. İstemler bölüm verisini de içerdiğinden her set kendi
    bölümünün istemleriyle sınanır."""
    from planlayici.ajanlar import istemler as ist

    denetimler = [
        (bolum, _set_istekleri((YORUMLAMA_SETI, GELISTIRME_SETI), SENARYOLAR)),
        (bolum2, _set_istekleri((IKINCI_YORUMLAMA,), IKINCI_SENARYOLAR)),
    ]
    for b, istekler in denetimler:
        metin = " ".join(getattr(ist, ad)(b) for ad in dir(ist) if ad.endswith("_sistem_istemi"))
        istemler = f" {_normal(metin)} "
        assert len(istekler) > 30
        for kimlik, istek in istekler:
            for parca in re.split(r"[.;,:]", istek):
                p = _normal(parca)
                if len(p.split()) >= 4:
                    assert f" {p} " not in istemler, (kimlik, parca)


def test_senaryolar_gecerli(bolum):
    senaryolar = json.loads(SENARYOLAR.read_text(encoding="utf-8"))
    assert len(senaryolar) == 8
    assert sum(1 for s in senaryolar if not s["cozulebilir"]) >= 3
    for s in senaryolar:
        assert s["aciklama"].strip() and s["istekler"]
        kosullar = kosullari_ayristir(s["beklenen_kosullar"])
        for kosul in kosullar:
            assert referans_hatalari(kosul, bolum) == [], (s["id"], referans_hatalari(kosul, bolum))
        if s["cozulebilir"]:
            assert s["beklenen_celiski"] == []
        else:
            assert s["beklenen_celiski"]
            assert all(0 <= i < len(kosullar) for i in s["beklenen_celiski"])
            assert all(kosullar[i].zorunlu for i in s["beklenen_celiski"])


# --- İkinci bölüm (genelleme) ---------------------------------------------------------------


def test_ikinci_bolum_verisi(bolum, bolum2):
    """Kimlikler ilk bölümle hiç çakışmaz: istem örneklerindeki kimlikleri (H5, BMT205, G2...)
    kopyalayan model ikinci bölümde yanlış çıkar, şans eseri doğru sayılmaz. Koşulsuz çözülür."""
    from planlayici.cozucu import coz

    def kimlikler(b):
        return {x.id for x in [*b.hocalar, *b.derslikler, *b.gruplar, *b.dersler]}

    assert not kimlikler(bolum) & kimlikler(bolum2)
    assert len(bolum2.gruplar) == 4 and sum(d.haftalik_saat for d in bolum2.dersler) == 50
    c = coz(bolum2, [], zaman_siniri_sn=30)
    assert c.durum == "cozuldu"
    assert denetle(bolum2, c.program, []).gecerli


def test_ikinci_yorumlama_seti_gecerli(bolum2):
    kayitlar = _yorumlama_kayitlari(IKINCI_YORUMLAMA)
    assert len(kayitlar) == 20
    assert len({k["id"] for k in kayitlar}) == 20
    assert Counter(k["zorluk"] for k in kayitlar) == {"kolay": 8, "orta": 7, "zor": 5}
    tipler = Counter()
    for k in kayitlar:
        assert k["istek"].strip()
        kosullar = kosullari_ayristir(k["beklenen"])
        assert kosullar, k["id"]
        for kosul in kosullar:
            assert referans_hatalari(kosul, bolum2) == [], (k["id"], referans_hatalari(kosul, bolum2))
            tipler[kosul.tip] += 1
    for tip in KOSUL_TIPLERI:
        assert tipler[tip] >= 2, (tip, tipler)


def test_ikinci_senaryolar_gecerli(bolum2):
    """Etiketlerin çözücüyle tutarlılığı test_deney_komutu_ikinci_bolum_altin'de sınanır."""
    senaryolar = json.loads(IKINCI_SENARYOLAR.read_text(encoding="utf-8"))
    assert len(senaryolar) == 6
    assert sum(1 for s in senaryolar if not s["cozulebilir"]) == 3
    assert not {s["id"] for s in senaryolar} & {s["id"] for s in json.loads(SENARYOLAR.read_text(encoding="utf-8"))}
    for s in senaryolar:
        assert s["aciklama"].strip() and s["istekler"]
        kosullar = kosullari_ayristir(s["beklenen_kosullar"])
        for kosul in kosullar:
            assert referans_hatalari(kosul, bolum2) == [], (s["id"], referans_hatalari(kosul, bolum2))
        if s["cozulebilir"]:
            assert s["beklenen_celiski"] == []
        else:
            assert s["beklenen_celiski"]
            assert all(0 <= i < len(kosullar) for i in s["beklenen_celiski"])
            assert all(kosullar[i].zorunlu for i in s["beklenen_celiski"])


def test_ikinci_bolum_istekleri_gelistirme_setinden_ayri():
    """İstemler geliştirme setine bakılarak ayarlandı; ikinci bölümün istekleri onun yakın benzeri
    olursa genelleme ölçümü iyimser çıkar. (Test setiyle paralel biçimli maddeler bilerek var.)"""
    gelistirme = [k["istek"] for k in _yorumlama_kayitlari(GELISTIRME_SETI)]
    ikinci = _set_istekleri((IKINCI_YORUMLAMA,), IKINCI_SENARYOLAR)
    for kimlik, istek in ikinci:
        for g in gelistirme:
            oran = difflib.SequenceMatcher(None, _normal(istek), _normal(g)).ratio()
            assert oran < 0.8, (kimlik, g, oran)
