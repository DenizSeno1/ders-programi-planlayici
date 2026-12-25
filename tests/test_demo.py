"""Demo sayfası (python -m planlayici.demo) testleri. LLM gerekmez: mock ya da altın koşullar."""

from pathlib import Path

import pytest

from planlayici.alan import Bolum
from planlayici.demo import kosul_aciklamasi, main, senaryo_bul
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def bolum() -> Bolum:
    return Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")


def _sayfa(tmp_path, *argv) -> str:
    yol = main([*argv, "--cikti", str(tmp_path / "demo.html")])
    return yol.read_text(encoding="utf-8")


def test_kosul_aciklamasi_butun_tipler(bolum):
    def a(**k):
        return kosul_aciklamasi(kosullari_ayristir([k])[0], bolum)

    assert a(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H1", gunler=["Cuma"]) == (
        "Prof. Dr. Ahmet Yılmaz (H1): Cuma, bütün gün ders olmasın"
    )
    assert a(tip="zaman_yasak", hedef_turu="grup", hedef_id="G1", saatler=[13, 14, 15, 16]) == (
        "1. Sınıf (G1): her gün, 13:00–17:00 arası ders olmasın"
    )
    assert a(tip="zaman_zorunlu", hedef_turu="hoca", hedef_id="H2", gunler=["Çarşamba", "Salı"]) == (
        "Doç. Dr. Ayşe Kaya (H2): dersler yalnızca Salı, Çarşamba günleri"
    )
    assert a(tip="zaman_zorunlu", hedef_turu="ders", hedef_id="MAT101", saatler=[9, 11]).endswith(
        "dersler yalnızca 09:00, 11:00 saatleri"
    )
    assert a(tip="ders_blok", ders_id="BMT301", blok_uzunlugu=2) == "Algoritma Analizi (BMT301): 2 saatlik bloklar halinde"
    assert a(tip="ders_derslik", ders_id="MAT101", derslik_id="AMFI") == "Matematik I (MAT101): Amfi (AMFI) dersliğinde"
    assert a(tip="gunluk_max_saat", hedef_turu="hoca", hedef_id="H2", max_saat=4).endswith("günde en çok 4 saat")
    assert a(tip="bos_gun", hedef_turu="grup", hedef_id="G3").endswith("haftada en az bir gün hiç ders olmasın")
    assert a(tip="ayni_gun_olmasin", ders_idler=["MAT101", "FIZ101"]) == (
        "Matematik I (MAT101), Fizik I (FIZ101): aynı gün olmasın"
    )
    # Bölümde olmayan kimlik hata vermez, okunur biçimde gösterilir
    assert "bilinmeyen hoca H99" in a(tip="zaman_yasak", hedef_turu="hoca", hedef_id="H99", gunler=["Cuma"])


def test_demo_kosullar_dosyasindan(tmp_path, bolum):
    html = _sayfa(tmp_path, "--kosullar", "veriler/ornek_kosullar.json")
    assert "Program bulundu" in html and "temel kurallar: uyuyor" in html and "kalite cezası" in html
    for g in bolum.gruplar:
        assert f"{g.ad} ({g.id}" in html
    assert "Ahmet Hoca cuma günleri gelemiyor" in html  # kaynak metinler istek olarak listelenir
    assert html.count("✓ sağlandı") == 4 and "✗" not in html
    assert "En küçük gevşetmeler" not in html  # yalnızca çözüm yoksa


def test_demo_cozumsuz_senaryo_celiskiyi_gosterir(tmp_path):
    html = _sayfa(tmp_path, "--senaryo", "S1", "--altin")
    assert "Çözüm yok" in html and "#0, #1" in html
    assert html.count("class='celisen'") == 2
    # LLM'siz kipte kural tabanlı açıklama; altın koşulların Türkçesiyle
    assert "kural tabanlı yedek" in html
    assert "Şu koşullar birlikte sağlanamıyor: &#x27;Doç. Dr. Ayşe Kaya (H2): dersler yalnızca" in html
    assert "Ayşe Hoca sadece salı ve çarşamba günleri gelebiliyor." in html  # senaryonun istekleri
    assert "İstekteki ifade" not in html  # altın koşulların kaynak metni yok
    # Çelişen iki koşulun da çözücünün bulduğu en küçük gevşetmesi yazılır
    bolum_ = html.split("<h2>En küçük gevşetmeler</h2>")[1].split("</ul>")[0]
    assert bolum_.count("<li>") == 2 and "#1: Günlük sınır" in bolum_


def test_demo_ikinci_bolum(tmp_path):
    senaryo, veri = senaryo_bul("ES4")
    assert veri.name == "ikinci_bolum.json"
    html = _sayfa(tmp_path, "--senaryo", "ES4", "--altin", "--kalite-yok")
    assert "Elektrik-Elektronik" in html and "Program bulundu" in html and "kalite aşaması kapalı" in html
    assert "kalite cezası" not in html
    assert html.count("✓ sağlandı") == len(senaryo["beklenen_kosullar"])


def test_demo_llm_ile_ve_kiyas(tmp_path, monkeypatch):
    # Mock LLM her isteğe boş koşul listesi döner; sadece LLM'in cevabı geçersiz program sayılır
    monkeypatch.setenv("LLM_SAGLAYICI", "mock")
    html = _sayfa(tmp_path, "Ahmet Hoca <script>alert(1)</script> cuma gelemiyor", "--kalite-yok", "--kiyas")
    assert "LLM: mock" in html and "Koşul yok." in html and "Program bulundu" in html
    assert "Kıyas: programı yalnızca LLM yazarsa" in html and "program vermedi" in html
    # İstek metni HTML'e kaçışlı yazılır
    assert "<script>alert" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_demo_arguman_hatalari(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["--cikti", str(tmp_path / "x.html")])  # istek yok
    with pytest.raises(SystemExit):
        main(["--altin", "--cikti", str(tmp_path / "x.html")])  # --altin senaryosuz
    with pytest.raises(KeyError):
        senaryo_bul("S99")
    assert senaryo_bul("es4") == senaryo_bul("ES4")
    with pytest.raises(SystemExit):
        main(["--senaryo", "S99", "--cikti", str(tmp_path / "x.html")])
    assert "Senaryo bulunamadı: S99 (olanlar: S1, " in capsys.readouterr().err
    with pytest.raises(SystemExit, match="koşul dosyası okunamadı: .*dosya yok"):
        main(["--kosullar", str(tmp_path / "yok.json"), "--cikti", str(tmp_path / "x.html")])
    assert not (tmp_path / "x.html").exists()
