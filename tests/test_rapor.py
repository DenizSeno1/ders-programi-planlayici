"""Rapor (sonuç tablosu) testleri: sahte sonuç dosyalarıyla."""

import json

from planlayici.degerlendirme.rapor import (
    ana_tablo,
    en_son,
    model_kiyas_tablosu,
    model_tablosu,
    senaryo_tablosu,
    sonuclari_yukle,
    tekrar_tablosu,
)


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


# --- Tekrarlı ölçüm (--tekrar ile koşulan deneyler) -------------------------------------------


def _yaz_tekrar(klasor, ad, set_adi, yontem, ozet, zaman, kontrol_yok=False, etiket="faz3",
                senaryolar=None, kesilen=0, istem="abc", model="m1", dusunme="none"):
    veri = {
        "ozet": ozet,
        "ayarlar": {"set": set_adi, "yontem": yontem, "sinir": None, "etiket": etiket,
                    "llm_kontrol_yok": kontrol_yok},
        "ortam": {
            "zaman": zaman, "git_commit": "c1", "git_degisiklik_var": False, "istem_surumu": istem,
            "llm": None if yontem == "altin" else {"model": model, "dusunme": dusunme},
            "llm_kullanim": None if yontem == "altin" else
            {"cagri_sayisi": 40, "prompt_token": 1, "cevap_token": 1, "kesilen_cevap": kesilen},
        },
    }
    if senaryolar is not None:
        veri["senaryolar"] = senaryolar
    (klasor / ad).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def _sen(kimlik, cozulebilir, tam_uyumlu=False, program_var=False, ek=None, dogru=None):
    return {"id": kimlik, "cozulebilir": cozulebilir, "tam_uyumlu": tam_uyumlu, "program_var": program_var,
            "celiski": None if dogru is None else {"bildirdi": True, "dogru": dogru}, "ek": ek or {}}


def _faz3_klasoru(klasor):
    yok = {"durum": "cozumsuz"}
    for i, (cozum, s5, kume) in enumerate([(1.0, True, True), (1.0, True, True), (0.5, False, False)]):
        _yaz_tekrar(klasor, f"z{i}.json", "senaryo", "zincir", _senaryo_ozeti(cozum, 1.0),
                    f"2026-12-20T10:0{i}:00", kontrol_yok=True, kesilen=1 if i == 2 else 0,
                    senaryolar=[_sen("S1", False, ek=yok, dogru=kume), _sen("S5", True, s5, True)])
    _yaz_tekrar(klasor, "za.json", "senaryo", "zincir", _senaryo_ozeti(1.0, 1.0), "2026-12-20T11:00:00",
                senaryolar=[_sen("S1", False, ek=yok, dogru=True), _sen("S5", True, True, True)])
    # Sadece LLM: biri "çözüm yok" dedi, diğerinin cevabı ayrıştırılamadı (sayılmaz)
    _yaz_tekrar(klasor, "s0.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.0, None), "2026-12-20T12:00:00",
                senaryolar=[_sen("S1", False, ek={"cozum_yok_dedi": True}), _sen("S5", True, False, True)])
    _yaz_tekrar(klasor, "s1.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.5, None), "2026-12-20T12:01:00",
                senaryolar=[_sen("S1", False, ek={"cozum_yok_dedi": False, "hata": "JSON yok"}),
                            _sen("S5", True, False, False)])
    _yaz_tekrar(klasor, "a0.json", "senaryo", "altin", _senaryo_ozeti(1.0, 1.0), "2026-12-20T09:00:00",
                senaryolar=[_sen("S1", False, ek=yok, dogru=True), _sen("S5", True, True, True)])
    _yaz_tekrar(klasor, "a-eski.json", "senaryo", "altin", _senaryo_ozeti(0.0, 0.0), "2026-12-01T09:00:00",
                etiket=None)  # başka etiket: süzülür
    for i, f1 in enumerate([0.9, 1.0]):
        _yaz_tekrar(klasor, f"y{i}.json", "yorumlama", "zincir", _yorumlama_ozeti(f1), f"2026-12-20T13:0{i}:00",
                    kontrol_yok=True)


def test_tekrar_tablosu(tmp_path):
    _faz3_klasoru(tmp_path)
    tablo = tekrar_tablosu(sonuclari_yukle(tmp_path), etiket="faz3")
    assert ("| Metrik | Zincir, öz-kontrol kapalı | Zincir, öz-kontrol açık | Sadece LLM "
            "| Altın (üst sınır) |") in tablo
    assert "| Koşu sayısı (yorumlama / senaryo) | 2 / 3 | – / 1 | – / 2 | – / 1 |" in tablo
    assert "| Yorumlama mikro F1 | 0.95 ± 0.07 | – | – | – |" in tablo
    assert "| Çözüm bulma oranı | 0.83 ± 0.29 | 1.00 | 0.25 ± 0.35 | 1.00 |" in tablo
    assert "| Doğru çelişki kümesi oranı | 1.00 ± 0.00 | 1.00 | – | 1.00 |" in tablo
    assert "| LLM çağrısı / senaryo | 5.0 ± 0.0 | 5.0 | 5.0 ± 0.0 | – |" in tablo
    assert "| Uzunluk sınırında kesilen LLM cevabı (senaryo, toplam) | 1 | 0 | 0 | – |" in tablo
    assert "Koşular: 9 dosya; model m1 (düşünme: none); istem abc; commit c1." in tablo
    assert "UYARI" not in tablo


def test_tekrar_tablosu_karisik_istem_uyarir(tmp_path):
    _faz3_klasoru(tmp_path)
    _yaz_tekrar(tmp_path, "z-baska.json", "senaryo", "zincir", _senaryo_ozeti(1.0, 1.0), "2026-12-21T10:00:00",
                kontrol_yok=True, istem="xyz")
    assert "UYARI: koşular farklı istem" in tekrar_tablosu(sonuclari_yukle(tmp_path), etiket="faz3")
    assert tekrar_tablosu([], etiket="faz3") == "Henüz sonuç yok."


def test_senaryo_tablosu(tmp_path):
    _faz3_klasoru(tmp_path)
    tablo = senaryo_tablosu(sonuclari_yukle(tmp_path), etiket="faz3")
    assert "| S1 | çözülemez | çözüm yok dedi 3/3, küme 2/3 | çözüm yok dedi 1/1, küme 1/1 | " \
           "çözüm yok dedi 1/2 | çözüm yok dedi 1/1, küme 1/1 |" in tablo
    assert "| S5 | çözülebilir | 2/3 | 1/1 | 0/2 | 1/1 |" in tablo
    assert senaryo_tablosu([]) == "Henüz senaryo sonucu yok."


# --- İkinci bölüm ve model kıyası -------------------------------------------------------------


def _ikinci_bolum_klasoru(klasor):
    """faz4 etiketli ikinci bölüm koşuları: senaryo2 / yorumlama2."""
    for i, cozum in enumerate([1.0, 0.5]):
        _yaz_tekrar(klasor, f"b2z{i}.json", "senaryo2", "zincir", _senaryo_ozeti(cozum, 0.5),
                    f"2026-12-21T10:0{i}:00", kontrol_yok=True, etiket="faz4",
                    senaryolar=[_sen("ES1", False, ek={"durum": "cozumsuz"}, dogru=i == 0),
                                _sen("ES4", True, i == 0, True)])
    _yaz_tekrar(klasor, "b2y.json", "yorumlama2", "zincir", _yorumlama_ozeti(0.8), "2026-12-21T11:00:00",
                kontrol_yok=True, etiket="faz4")


def test_bolum_2_tablolari_ikinci_setleri_kullanir(tmp_path):
    _faz3_klasoru(tmp_path)
    _ikinci_bolum_klasoru(tmp_path)
    sonuclar = sonuclari_yukle(tmp_path)
    tablo = tekrar_tablosu(sonuclar, etiket="faz4", bolum=2)
    assert "| Koşu sayısı (yorumlama / senaryo) | 1 / 2 | – / – | – / – | – / – |" in tablo
    assert "| Yorumlama mikro F1 | 0.80 | – | – | – |" in tablo
    assert "| Çözüm bulma oranı | 0.75 ± 0.35 | – | – | – |" in tablo
    # Bölüm 1 tablosu ikinci bölümün koşularını almaz (etiketler birlikte verilse de)
    assert "| Koşu sayısı (yorumlama / senaryo) | 2 / 3 |" in tekrar_tablosu(sonuclar, etiket="faz3,faz4")
    sen = senaryo_tablosu(sonuclar, etiket="faz4", bolum=2)
    assert "| ES1 | çözülemez | çözüm yok dedi 2/2, küme 1/2 | – | – | – |" in sen
    assert "| ES4 | çözülebilir | 1/2 | – | – | – |" in sen
    assert "S1" not in sen.replace("ES1", "")


def test_etiket_virgulle_birden_cok(tmp_path):
    _faz3_klasoru(tmp_path)
    _yaz_tekrar(tmp_path, "y-faz4.json", "yorumlama", "zincir", _yorumlama_ozeti(0.8), "2026-12-21T13:00:00",
                kontrol_yok=True, etiket="faz4")
    sonuclar = sonuclari_yukle(tmp_path)
    assert "| Koşu sayısı (yorumlama / senaryo) | 2 / 3 |" in tekrar_tablosu(sonuclar, etiket="faz3")
    assert "| Koşu sayısı (yorumlama / senaryo) | 3 / 3 |" in tekrar_tablosu(sonuclar, etiket="faz3, faz4")


def test_model_kiyas_tablosu(tmp_path):
    _faz3_klasoru(tmp_path)  # m1, bölüm 1
    for i, f1 in enumerate([0.5, 0.7]):
        _yaz_tekrar(tmp_path, f"m2y{i}.json", "yorumlama", "zincir", _yorumlama_ozeti(f1),
                    f"2026-12-22T10:0{i}:00", kontrol_yok=True, etiket="faz4", model="m2")
    _yaz_tekrar(tmp_path, "m2s.json", "senaryo", "sadece_llm", _senaryo_ozeti(0.0, None), "2026-12-22T11:00:00",
                etiket="faz4", model="m2")
    _ikinci_bolum_klasoru(tmp_path)  # m1, bölüm 2: bölüm 1 tablosuna girmez
    sonuclar = sonuclari_yukle(tmp_path)

    tablo = model_kiyas_tablosu(sonuclar, etiket="faz3,faz4", bolum=1)
    assert "| Metrik | m1 | m2 |" in tablo
    assert ("| Koşu sayısı (yorumlama kapalı/açık · senaryo kapalı/açık/sadece LLM) "
            "| 2/0 · 3/1/2 | 2/0 · 0/0/1 |") in tablo
    assert "| Yorumlama mikro F1, öz-kontrol kapalı | 0.95 ± 0.07 | 0.60 ± 0.14 |" in tablo
    assert "| Yorumlama mikro F1, öz-kontrol açık | – | – |" in tablo
    assert "| Tam uyumlu program, sadece LLM | 0.25 ± 0.35 | 0.00 |" in tablo
    assert "| Uzunluk sınırında kesilen LLM cevabı (toplam) | 1 | 0 |" in tablo
    assert "- m1: 8 dosya; düşünme none; istem abc; etiket faz3." in tablo
    assert "UYARI" not in tablo

    tablo2 = model_kiyas_tablosu(sonuclar, etiket="faz4", bolum=2)
    assert "| Metrik | m1 |" in tablo2 and "m2" not in tablo2
    assert "| Koşu sayısı (yorumlama kapalı/açık · senaryo kapalı/açık/sadece LLM) | 1/0 · 2/0/0 |" in tablo2
    assert model_kiyas_tablosu(sonuclar, etiket="yok") == "Henüz sonuç yok."


def test_model_kiyas_tablosu_farkli_dusunme_uyarir(tmp_path):
    _faz3_klasoru(tmp_path)
    _yaz_tekrar(tmp_path, "m2y.json", "yorumlama", "zincir", _yorumlama_ozeti(0.5), "2026-12-22T10:00:00",
                kontrol_yok=True, model="m2", dusunme=None)
    tablo = model_kiyas_tablosu(sonuclari_yukle(tmp_path), etiket="faz3")
    assert "- m2: 1 dosya; düşünme varsayılan;" in tablo
    assert "UYARI: modeller farklı istem ya da düşünme" in tablo
