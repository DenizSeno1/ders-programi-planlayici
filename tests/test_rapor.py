"""Rapor (sonuç tablosu) testleri: sahte sonuç dosyalarıyla."""

import json

from planlayici.degerlendirme.rapor import ana_tablo, en_son, model_tablosu, sonuclari_yukle


def _yaz(klasor, ad, set_adi, yontem, ozet, zaman, model=None, sinir=None, etiket=None, kullanim=None):
    veri = {
        "ozet": ozet,
        "ayarlar": {"set": set_adi, "yontem": yontem, "sinir": sinir, "etiket": etiket,
                    "llm_kontrol_yok": False},
        "ortam": {
            "zaman": zaman,
            "llm": {"saglayici": "openai_uyumlu", "model": model, "json_modu": "sema", "dusunme": None}
            if model else None,
            "llm_kullanim": kullanim,
        },
    }
    (klasor / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def _senaryo_ozeti(cozum, celiski):
    return {"senaryo_sayisi": 8, "cozum_bulma_orani": cozum, "tam_uyumlu_cozum_orani": cozum,
            "ortalama_kosul_uyum": cozum, "cozulemezde_program_orani": 0.0,
            "celiski_tespit_orani": celiski, "celiski_dogru_orani": celiski, "ortalama_sure_sn": 1.5}


def _yorumlama_ozeti(f1):
    return {"ornek_sayisi": 40, "mikro_f1": f1, "tam_eslesme_orani": f1 - 0.1, "hatali_ornek_sayisi": 0,
            "zorluga_gore": {"kolay": {"tam_eslesme_orani": 0.9}, "orta": {"tam_eslesme_orani": 0.7},
                             "zor": {"tam_eslesme_orani": 0.5}},
            "dogrulama": {"ilk_denemede_gecerli_orani": 0.95}, "ortalama_sure_sn": 4.0}


def test_ana_tablo_ve_secim(tmp_path):
    _yaz(tmp_path, "a.json", "yorumlama", "zincir", _yorumlama_ozeti(0.70), "2026-12-10T10:00:00", "m1")
    _yaz(tmp_path, "b.json", "yorumlama", "zincir", _yorumlama_ozeti(0.85), "2026-12-11T10:00:00", "m1")
    # Daha yeni ama kırpılmış koşu: tam koşu varken seçilmez
    _yaz(tmp_path, "c.json", "yorumlama", "zincir", _yorumlama_ozeti(0.20), "2026-12-12T10:00:00", "m1", sinir=5)
    _yaz(tmp_path, "d.json", "senaryo", "zincir", _senaryo_ozeti(1.0, 0.75), "2026-12-11T11:00:00", "m1",
         kullanim={"cagri_sayisi": 40, "prompt_token": 1, "cevap_token": 1, "kesilen_cevap": 0})
    _yaz(tmp_path, "e.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.25, None), "2026-12-11T12:00:00", "m1")
    _yaz(tmp_path, "f.json", "senaryo", "altin", _senaryo_ozeti(1.0, 1.0), "2026-12-01T09:00:00")
    _yaz(tmp_path, "g.json", "senaryo", "zincir", _senaryo_ozeti(0.0, 0.0), "2026-12-12T11:00:00", "m2")
    (tmp_path / "bozuk.json").write_text("{", encoding="utf-8")
    (tmp_path / "ilgisiz.json").write_text('{"x": 1}', encoding="utf-8")

    sonuclar = sonuclari_yukle(tmp_path)
    assert len(sonuclar) == 7
    assert en_son(sonuclar, "yorumlama", "zincir")["_dosya"] == "b.json"
    assert en_son(sonuclar, "senaryo", "zincir")["_dosya"] == "g.json"
    assert en_son(sonuclar, "senaryo", "zincir", model="m1")["_dosya"] == "d.json"
    assert en_son(sonuclar, "senaryo", "altin", model="m1")["_dosya"] == "f.json"  # altın süzülmez

    tablo = ana_tablo(sonuclar, model="m1")
    assert "| Yorumlama mikro F1 | 0.85 | – | – |" in tablo
    assert "| Çözüm bulma oranı | 1.00 | 0.25 | 1.00 |" in tablo
    assert "| Doğru çelişki kümesi oranı | 0.75 | – | 1.00 |" in tablo
    assert "| LLM çağrısı / senaryo | 5.0 | – | – |" in tablo
    assert "`d.json` (model m1)" in tablo


def test_model_tablosu(tmp_path):
    _yaz(tmp_path, "a.json", "yorumlama", "zincir", _yorumlama_ozeti(0.70), "2026-12-10T10:00:00", "m1")
    _yaz(tmp_path, "b.json", "yorumlama", "zincir", _yorumlama_ozeti(0.80), "2026-12-11T10:00:00", "m1")
    _yaz(tmp_path, "c.json", "yorumlama", "zincir", _yorumlama_ozeti(0.90), "2026-12-11T10:00:00", "m2",
         etiket="istem-v2")
    tablo = model_tablosu(sonuclari_yukle(tmp_path))
    satirlar = [s for s in tablo.splitlines() if s.startswith("| m")]
    assert len(satirlar) == 2  # m1'in yalnızca en son koşusu
    assert satirlar[0].startswith("| m1 | – | sema | varsayılan | açık | 40 | 0.80 |")
    assert "0.90 / 0.70 / 0.50" in satirlar[0] and "| 0.95 |" in satirlar[0]
    assert satirlar[1].startswith("| m2 | istem-v2 |")
    assert model_tablosu([]) == "Henüz yorumlama (zincir) sonucu yok."
