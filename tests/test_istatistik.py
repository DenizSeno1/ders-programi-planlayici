"""Wilson aralığı, kesin McNemar ve belirsizlik tabloları (sentetik sonuçlarla)."""

import pytest

from planlayici.degerlendirme.belirsizlik import (
    birim_basarilari,
    guven_tablosu,
    kiyas,
    kiyas_tablosu,
    oran_ve_n,
    tam_uyumlu,
    uzlasma_tablosu,
    yorumlama_tam,
)
from planlayici.degerlendirme.istatistik import aralik_metni, cogunluk, mcnemar_p, p_metni, wilson


def test_wilson_bilinen_degerler():
    alt, ust = wilson(0.5, 10)
    assert alt == pytest.approx(0.2366, abs=1e-4) and ust == pytest.approx(0.7634, abs=1e-4)
    # Uçlarda da aralık verir, 0-1 dışına taşmaz
    assert wilson(0.0, 7) == pytest.approx((0.0, 0.3543), abs=1e-4)
    assert wilson(1.0, 4) == pytest.approx((0.5101, 1.0), abs=1e-4)
    assert aralik_metni(1.0, 4) == "1.00 [0.51–1.00]"


@pytest.mark.parametrize("oran, n", [(0.5, 0), (1.2, 5), (-0.1, 5)])
def test_wilson_gecersiz_girdi(oran, n):
    with pytest.raises(ValueError):
        wilson(oran, n)


def test_mcnemar_kesin():
    assert mcnemar_p(4, 0) == pytest.approx(0.125)  # 4 senaryoda ulaşılabilecek en küçük p
    assert mcnemar_p(0, 0) == 1.0
    assert mcnemar_p(10, 2) == pytest.approx(2 * 79 / 4096)
    assert mcnemar_p(3, 3) == 1.0
    assert mcnemar_p(2, 10) == mcnemar_p(10, 2)
    assert p_metni(0.0004) == "<0.001" and p_metni(0.125) == "0.125"


def test_cogunluk():
    assert cogunluk([True, True, False]) and not cogunluk([True, False, False])
    assert not cogunluk([True, False])  # yarı yarıya başarısız


# --- Sentetik sonuç dosyaları -----------------------------------------------------------------


def _ortam(model):
    return {"llm": {"model": model}, "istem_surumu": "x", "git_commit": "abc"}


def _yorumlama(model, tamlar, tekrar_no=1):
    return {
        "ayarlar": {"set": "yorumlama", "yontem": "zincir", "llm_kontrol_yok": True, "etiket": "t",
                    "tekrar_no": tekrar_no},
        "ortam": _ortam(model),
        "ozet": {},
        "ornekler": [{"id": f"Y{i}", "karsilastirma": {"tam_eslesme": t}} for i, t in enumerate(tamlar)],
    }


def _senaryo(model, yontem, uyumlar, kontrol_yok=True):
    return {
        "ayarlar": {"set": "senaryo", "yontem": yontem, "llm_kontrol_yok": kontrol_yok, "etiket": "t"},
        "ortam": _ortam(model),
        "ozet": {},
        "senaryolar": [
            {"id": f"S{i}", "cozulebilir": True, "tam_uyumlu": u} for i, u in enumerate(uyumlar)
        ] + [{"id": "S9", "cozulebilir": False, "tam_uyumlu": False, "program_var": yontem == "sadece_llm",
              "celiski": {"dogru": True} if yontem == "zincir" else None,
              "ek": {"durum": "cozumsuz"} if yontem == "zincir" else {"cozum_yok_dedi": False}}],
    }


def test_birim_basarilari_ve_oran():
    kosular = [_yorumlama("m", [True, False, True]), _yorumlama("m", [True, True, True], 2)]
    b = birim_basarilari(kosular, yorumlama_tam)
    assert b == {"Y0": [True, True], "Y1": [False, True], "Y2": [True, True]}
    oran, n = oran_ve_n(b)
    assert oran == pytest.approx(5 / 6) and n == 3  # n koşu sayısı değil, birim sayısı
    assert oran_ve_n({}) is None


def test_kiyas_cogunlukla():
    a = {"S0": [True, True, False], "S1": [True, True, True], "S2": [False, False, True]}
    b = {"S0": [False, False, False], "S1": [True, True, True], "S2": [True, True, True], "S3": [True]}
    assert kiyas(a, b) == (3, 1, 1, 1.0)  # S3 ortak değil; S1 uyuşuyor


def test_guven_ve_kiyas_tablosu():
    sonuclar = [
        _yorumlama("a", [True] * 10),
        _yorumlama("b", [True] * 2 + [False] * 8),
        _senaryo("a", "zincir", [True] * 4),
        _senaryo("a", "sadece_llm", [False] * 4),
    ]
    tablo = guven_tablosu(sonuclar, "t", 1)
    assert "| Yorumlama tam eşleşme, öz-kontrol kapalı (n = 10 istek) | 1.00 [0.72–1.00] | 0.20 [" in tablo
    assert "Tam uyumlu program, zincir öz-kontrol kapalı (n = 4 senaryo) | 1.00 [0.51–1.00] | – |" in tablo
    assert "Doğru çelişki kümesi, zincir öz-kontrol kapalı (n = 1 senaryo) | 1.00 [" in tablo
    k = kiyas_tablosu(sonuclar, "t", 1)
    assert "| a: A zincir (öz-kontrol kapalı), B sadece LLM | Tam uyumlu program | 4 | 4 | 0 | 0.125 |" in k
    assert "| A a, B b (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | 10 | 8 | 0 | 0.008 |" in k
    assert "4 senaryoda 0.125" in k
    assert tam_uyumlu(sonuclar[2]) == {f"S{i}": True for i in range(4)}


def _uzlasma(model, kosular, tekrar_no=1):
    """kosular: {senaryo: [(eylem, durum), ...]}; boş liste yedeğe düşen koşu."""
    kayitlar = [
        {"id": i, "kaynak": "llm" if o else "kural", "llm_sure_sn": 2.0 if o else None,
         "oneriler": [{"eylem": e, "durum": d} for e, d in o]}
        for i, o in kosular.items()
    ]
    return {
        "ayarlar": {"set": "uzlasma-test", "yontem": "uzlastirici", "etiket": "u", "tekrar_no": tekrar_no},
        "ortam": _ortam(model),
        "ozet": {"kosu_sayisi": len(kayitlar), "yedege_dusen": sum(1 for k in kayitlar if k["kaynak"] == "kural")},
        "senaryolar": kayitlar,
    }


def test_uzlasma_tablosu():
    sonuclar = [
        _uzlasma("a", {"S1": [("degistir", "cozuyor"), ("kapat", "cozuyor")], "S2": [("tercihe_cevir", "cozuyor")]}),
        _uzlasma("a", {"S1": [("degistir", "cozmuyor")], "S2": []}, 2),
        _uzlasma("b", {"S1": [("degistir", "gecersiz")], "S2": [("degistir", "cozuyor")]}),
    ]
    t = uzlasma_tablosu(sonuclar, "u")
    assert "| Koşu (senaryo × tekrar) | 4 | 2 |" in t
    # a: 4 koşunun 1'inde değiştirerek çözen öneri var; n = 2 senaryo
    assert "| **Değiştirerek çözen koşu** [Wilson %95, n = 2 senaryo] | 0.25 [" in t
    assert "| Çözen öneri / öneri | 3/4 (0.75) | 1/2 (0.50) |" in t
    assert "| Geçerli yapı / öneri | 4/4 (1.00) | 1/2 (0.50) |" in t
    assert "| Eylem: değiştir (çözen / önerilen) | 1/2 | 1/2 |" in t
    assert "| Yedeğe düşen koşu | 1 | 0 |" in t
    assert "| S1 | 1/2 · 1/2 | 0/1 · 0/1 |" in t and "| S2 | 0/2 · 1/2 | 1/1 · 1/1 |" in t
    assert "| a | b | 2 | 0 | 1 | 1.000 |" in t  # çoğunluk: a hiçbir senaryoda, b S2'de
    assert uzlasma_tablosu(sonuclar, "yok") == "Henüz uzlaşma sonucu yok."


def test_rapor_komutu_guven_ve_uzlasma(tmp_path, monkeypatch, capsys):
    import json
    import sys

    from planlayici.degerlendirme import rapor

    dosyalar = {
        "yorumlama_a.json": _yorumlama("a", [True] * 10),
        "senaryo_a_zincir.json": _senaryo("a", "zincir", [True] * 4),
        "senaryo_a_sadece.json": _senaryo("a", "sadece_llm", [False] * 4),
        "uzlasma_a.json": _uzlasma("a", {"S1": [("degistir", "cozuyor")]}),
    }
    for ad, veri in dosyalar.items():
        (tmp_path / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    cikti = tmp_path / "tablo.md"
    monkeypatch.setattr(sys, "argv", ["rapor", "--klasor", str(tmp_path), "--guven", "--uzlasma", "--bolum", "1",
                                      "--cikti", str(cikti)])
    rapor.main()
    metin = cikti.read_text(encoding="utf-8")
    assert "## Güven aralıkları, bölüm 1" in metin and "### Kıyaslar, bölüm 1 (kesin McNemar)" in metin
    assert "| Yorumlama tam eşleşme, öz-kontrol kapalı (n = 10 istek) | 1.00 [0.72–1.00] |" in metin
    assert "## Uzlaşma önerilerinin denetimi (test seti)" in metin
    assert "| **Değiştirerek çözen koşu** [Wilson %95, n = 1 senaryo] | 1.00 [0.21–1.00] |" in metin
    assert "Yazıldı:" in capsys.readouterr().out
