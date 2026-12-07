"""Deney sonuçlarını Markdown tablolara döker.

    python -m planlayici.degerlendirme.rapor                       # en son sonuçlar
    python -m planlayici.degerlendirme.rapor --model qwen3.5:9b    # yalnızca bu modelin sonuçları
    python -m planlayici.degerlendirme.rapor --etiket istem-v2 --cikti tablo.md
    python -m planlayici.degerlendirme.rapor --etiket faz3 --tekrarli --cikti faz3.md

İki tablo yazar:
1. Ana kıyas: zincir / sadece LLM / altın. Her yöntem için en son sonuç dosyası kullanılır;
   tam set koşuları --sinir'li (kırpılmış) koşulara tercih edilir.
2. Model bazında yorumlama doğruluğu (docs/YEREL_LLM.md "Denenen modeller" tablosu için).

--tekrarli ile bunların yerine tekrarlı ölçüm tabloları yazılır (--tekrar ile koşulan deneyler
için): her ayarın bütün koşularının ortalaması ± sapması ve senaryo bazında kaç tekrarda
başarılı olunduğu. Zincir, öz-kontrol açık ve kapalı olarak iki sütuna ayrılır.

Windows PowerShell'de çıktıyı `>` ile dosyaya yönlendirmek yerine --cikti kullanın; `>` dosyayı
UTF-16 yazar.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from datetime import datetime
from pathlib import Path

from planlayici.degerlendirme.calistir import SONUC_KLASORU

YONTEMLER = (("zincir", "Zincir (bizim)"), ("sadece_llm", "Sadece LLM"), ("altin", "Altın (üst sınır)"))

# Tekrarlı tablonun sütunları: (yöntem, llm_kontrol_yok süzgeci, başlık). None: süzgeç yok.
TEKRAR_SUTUNLARI = (
    ("zincir", True, "Zincir, öz-kontrol kapalı"),
    ("zincir", False, "Zincir, öz-kontrol açık"),
    ("sadece_llm", None, "Sadece LLM"),
    ("altin", None, "Altın (üst sınır)"),
)

# (satır başlığı, set, özet alanı)
ANA_SATIRLAR = (
    ("Yorumlama mikro F1", "yorumlama", "mikro_f1"),
    ("Yorumlama tam eşleşme oranı", "yorumlama", "tam_eslesme_orani"),
    ("Çözüm bulma oranı", "senaryo", "cozum_bulma_orani"),
    ("Tam uyumlu çözüm oranı", "senaryo", "tam_uyumlu_cozum_orani"),
    ("Ortalama zorunlu koşul uyumu", "senaryo", "ortalama_zorunlu_uyum"),
    # Not: ortalama_tercih_uyum tabloya alınmadı. Tercihi olmayan senaryoda program yoksa da
    # 1.0 sayıldığı için program üretemeyen yöntemi olduğundan iyi gösterir.
    ("Ortalama koşul uyumu", "senaryo", "ortalama_kosul_uyum"),
    ("Çözülemezde yine de program verme (düşük iyi)", "senaryo", "cozulemezde_program_orani"),
    ("Çelişki tespit oranı", "senaryo", "celiski_tespit_orani"),
    ("Doğru çelişki kümesi oranı", "senaryo", "celiski_dogru_orani"),
    ("Ortalama süre (sn / senaryo)", "senaryo", "ortalama_sure_sn"),
)

_DAMGA = re.compile(r"(\d{8}_\d{6})")


def sonuclari_yukle(klasor: str | Path = SONUC_KLASORU) -> list[dict]:
    """Klasördeki deney sonucu JSON'larını okur (ozet + ayarlar içerenler)."""
    sonuclar = []
    for yol in sorted(Path(klasor).glob("*.json")):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(veri, dict) and "ozet" in veri and "ayarlar" in veri:
            veri["_dosya"] = yol.name
            sonuclar.append(veri)
    return sonuclar


def _llm(s: dict) -> dict:
    return (s.get("ortam") or {}).get("llm") or {}


def _zaman(s: dict) -> datetime:
    z = (s.get("ortam") or {}).get("zaman")
    if z:
        try:
            return datetime.fromisoformat(z)
        except ValueError:
            pass
    m = _DAMGA.search(s.get("_dosya", ""))
    return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S") if m else datetime.min


def en_son(
    sonuclar: list[dict], set_adi: str, yontem: str, model: str | None = None, etiket: str | None = None
) -> dict | None:
    """Bir (set, yöntem) için en son sonuç. Model/etiket süzgeci LLM'siz altın yöntemine uygulanmaz."""
    adaylar = [
        s for s in sonuclar if s["ayarlar"].get("set") == set_adi and s["ayarlar"].get("yontem") == yontem
    ]
    if yontem != "altin":
        if model is not None:
            adaylar = [s for s in adaylar if _llm(s).get("model") == model]
        if etiket is not None:
            adaylar = [s for s in adaylar if s["ayarlar"].get("etiket") == etiket]
    tam = [s for s in adaylar if not s["ayarlar"].get("sinir")]
    return max(tam or adaylar, key=_zaman, default=None)


def _bicim(deger) -> str:
    if deger is None:
        return "–"
    if isinstance(deger, float):
        return f"{deger:.2f}"
    return str(deger)


def _cagri_orani(s: dict | None) -> float | None:
    if s is None:
        return None
    kullanim = (s.get("ortam") or {}).get("llm_kullanim")
    n = s["ozet"].get("senaryo_sayisi") or s["ozet"].get("ornek_sayisi")
    if not kullanim or not n:
        return None
    return kullanim["cagri_sayisi"] / n


def _cagri_basina(s: dict | None) -> str:
    oran = _cagri_orani(s)
    return "–" if oran is None else f"{oran:.1f}"


def ana_tablo(sonuclar: list[dict], model: str | None = None, etiket: str | None = None) -> str:
    secilen = {
        (set_adi, yontem): en_son(sonuclar, set_adi, yontem, model, etiket)
        for set_adi in ("yorumlama", "senaryo")
        for yontem, _ in YONTEMLER
    }
    satirlar = [
        "| Metrik | " + " | ".join(baslik for _, baslik in YONTEMLER) + " |",
        "|---|" + "---|" * len(YONTEMLER),
    ]
    for baslik, set_adi, alan in ANA_SATIRLAR:
        hucreler = []
        for yontem, _ in YONTEMLER:
            s = secilen[(set_adi, yontem)]
            hucreler.append(_bicim(s["ozet"].get(alan)) if s is not None else "–")
        satirlar.append(f"| {baslik} | " + " | ".join(hucreler) + " |")
    satirlar.append(
        "| LLM çağrısı / senaryo | "
        + " | ".join(_cagri_basina(secilen[("senaryo", y)]) for y, _ in YONTEMLER)
        + " |"
    )

    kaynaklar = []
    for (set_adi, yontem), s in secilen.items():
        if s is None:
            continue
        not_ = []
        if s["ayarlar"].get("sinir"):
            not_.append(f"yalnızca ilk {s['ayarlar']['sinir']} örnek")
        llm = _llm(s)
        if llm.get("model"):
            not_.append(f"model {llm['model']}")
        if s["ayarlar"].get("etiket"):
            not_.append(f"etiket {s['ayarlar']['etiket']}")
        ek = f" ({', '.join(not_)})" if not_ else ""
        kaynaklar.append(f"- {set_adi}/{yontem}: `{s['_dosya']}`{ek}")
    if kaynaklar:
        satirlar += ["", "Kaynak dosyalar:", *kaynaklar]
    return "\n".join(satirlar)


def _sutun_kosulari(
    sonuclar: list[dict],
    set_adi: str,
    yontem: str,
    kontrol_yok: bool | None,
    model: str | None = None,
    etiket: str | None = None,
) -> list[dict]:
    """Bir sütunun bütün tam set koşuları (kırpılmışlar hariç), zamana göre sıralı.

    `kontrol_yok` None ise öz-kontrol ayarına bakılmaz. Etiket süzgeci her yönteme, model
    süzgeci LLM kullanan yöntemlere uygulanır.
    """
    adaylar = [
        s
        for s in sonuclar
        if s["ayarlar"].get("set") == set_adi
        and s["ayarlar"].get("yontem") == yontem
        and not s["ayarlar"].get("sinir")
        and (kontrol_yok is None or bool(s["ayarlar"].get("llm_kontrol_yok")) == kontrol_yok)
    ]
    if etiket is not None:
        adaylar = [s for s in adaylar if s["ayarlar"].get("etiket") == etiket]
    if model is not None and yontem != "altin":
        adaylar = [s for s in adaylar if _llm(s).get("model") == model]
    return sorted(adaylar, key=_zaman)


def _ort_sapma(degerler: list, basamak: int = 2) -> str:
    """Ortalama ± örneklem standart sapması; tek değerde yalnızca değer, hiç yoksa '–'."""
    degerler = [d for d in degerler if d is not None]
    if not degerler:
        return "–"
    ort = statistics.fmean(degerler)
    if len(degerler) == 1:
        return f"{ort:.{basamak}f}"
    return f"{ort:.{basamak}f} ± {statistics.stdev(degerler):.{basamak}f}"


def tekrar_tablosu(sonuclar: list[dict], model: str | None = None, etiket: str | None = None) -> str:
    """Tekrarlı ölçüm: her sütunda o ayarın bütün koşularının ortalaması ± sapması.

    Ana tablodan farkı: en son koşuyu değil bütün koşuları kullanır ve zinciri öz-kontrol
    ayarına göre iki sütuna ayırır.
    """
    kosular = {
        (set_adi, yontem, kontrol_yok): _sutun_kosulari(sonuclar, set_adi, yontem, kontrol_yok, model, etiket)
        for set_adi in ("yorumlama", "senaryo")
        for yontem, kontrol_yok, _ in TEKRAR_SUTUNLARI
    }

    def satir(baslik: str, hucreler: list[str]) -> str:
        return f"| {baslik} | " + " | ".join(hucreler) + " |"

    def say(set_adi: str, yontem: str, kontrol_yok: bool | None) -> str:
        return str(len(kosular[(set_adi, yontem, kontrol_yok)]) or "–")

    satirlar = [
        satir("Metrik", [b for _, _, b in TEKRAR_SUTUNLARI]),
        "|---|" + "---|" * len(TEKRAR_SUTUNLARI),
        satir(
            "Koşu sayısı (yorumlama / senaryo)",
            [f"{say('yorumlama', y, k)} / {say('senaryo', y, k)}" for y, k, _ in TEKRAR_SUTUNLARI],
        ),
    ]
    for baslik, set_adi, alan in ANA_SATIRLAR:
        basamak = 1 if alan == "ortalama_sure_sn" else 2
        satirlar.append(
            satir(
                baslik,
                [
                    _ort_sapma([s["ozet"].get(alan) for s in kosular[(set_adi, y, k)]], basamak)
                    for y, k, _ in TEKRAR_SUTUNLARI
                ],
            )
        )
    satirlar.append(
        satir(
            "LLM çağrısı / senaryo",
            [_ort_sapma([_cagri_orani(s) for s in kosular[("senaryo", y, k)]], 1) for y, k, _ in TEKRAR_SUTUNLARI],
        )
    )
    satirlar.append(
        satir(
            "Uzunluk sınırında kesilen LLM cevabı (senaryo, toplam)",
            [
                str(sum(((s.get("ortam") or {}).get("llm_kullanim") or {}).get("kesilen_cevap", 0) for s in ks))
                if ks and y != "altin"
                else "–"
                for y, k, _ in TEKRAR_SUTUNLARI
                for ks in [kosular[("senaryo", y, k)]]
            ],
        )
    )

    dahil = [s for ks in kosular.values() for s in ks]
    if not dahil:
        return "Henüz sonuç yok."
    istem = sorted({(s.get("ortam") or {}).get("istem_surumu") or "?" for s in dahil})
    llm = sorted(
        {f"{_llm(s).get('model')} (düşünme: {_llm(s).get('dusunme') or 'varsayılan'})" for s in dahil if _llm(s)}
    )
    commit = sorted({(s.get("ortam") or {}).get("git_commit") or "?" for s in dahil})
    satirlar += [
        "",
        f"Koşular: {len(dahil)} dosya; model {', '.join(llm) or '–'}; istem {', '.join(istem)}; "
        f"commit {', '.join(commit)}.",
    ]
    if any((s.get("ortam") or {}).get("git_degisiklik_var") for s in dahil):
        satirlar.append("UYARI: commit edilmemiş değişiklikle koşulan dosya var.")
    if len(istem) > 1 or len(llm) > 1:
        satirlar.append(
            "UYARI: koşular farklı istem ya da LLM ayarlarından geliyor, ortalamalar karışık. "
            "--etiket ya da --model ile süzün."
        )
    return "\n".join(satirlar)


def _cozum_yok_dedi(sen: dict) -> bool:
    """Senaryoda yöntem açıkça "çözüm yok" dedi mi? (Ayrıştırılamayan cevap sayılmaz.)"""
    ek = sen.get("ek") or {}
    if "cozum_yok_dedi" in ek:  # sadece LLM
        return bool(ek["cozum_yok_dedi"])
    if "durum" in ek:  # zincir ve altın: çözücünün kararı
        return ek["durum"] == "cozumsuz"
    return not sen.get("program_var")


def senaryo_tablosu(sonuclar: list[dict], model: str | None = None, etiket: str | None = None) -> str:
    """Senaryo başına kaç tekrarda başarılı olunduğu.

    Çözülebilir senaryoda başarı tam uyumlu programdır. Çözülemezde yöntemin açıkça "çözüm yok"
    demesi sayılır (ayrıştırılamayan cevap sayılmaz); çelişki bildiren yöntemde "küme",
    bildirilen çelişki kümesinin beklenenle aynı olduğu tekrar sayısıdır.
    """
    sutunlar = [
        (baslik, _sutun_kosulari(sonuclar, "senaryo", y, k, model, etiket)) for y, k, baslik in TEKRAR_SUTUNLARI
    ]
    cozulebilir: dict[str, bool] = {}
    for _, kosular in sutunlar:
        for s in kosular:
            for sen in s.get("senaryolar", []):
                cozulebilir.setdefault(sen["id"], sen["cozulebilir"])
    if not cozulebilir:
        return "Henüz senaryo sonucu yok."
    satirlar = [
        "| Senaryo | Tür | " + " | ".join(b for b, _ in sutunlar) + " |",
        "|---|---|" + "---|" * len(sutunlar),
    ]
    for kimlik, cozulur in cozulebilir.items():
        hucreler = []
        for _, kosular in sutunlar:
            kayitlar = [sen for s in kosular for sen in s.get("senaryolar", []) if sen["id"] == kimlik]
            n = len(kayitlar)
            if not n:
                hucreler.append("–")
            elif cozulur:
                hucreler.append(f"{sum(1 for x in kayitlar if x['tam_uyumlu'])}/{n}")
            else:
                metin = f"çözüm yok dedi {sum(1 for x in kayitlar if _cozum_yok_dedi(x))}/{n}"
                celiskiler = [x["celiski"] for x in kayitlar if x.get("celiski") is not None]
                if celiskiler:
                    metin += f", küme {sum(1 for c in celiskiler if c['dogru'])}/{n}"
                hucreler.append(metin)
        tur = "çözülebilir" if cozulur else "çözülemez"
        satirlar.append(f"| {kimlik} | {tur} | " + " | ".join(hucreler) + " |")
    return "\n".join(satirlar)


def model_tablosu(sonuclar: list[dict]) -> str:
    """Yorumlama (zincir) sonuçları: her ayar grubu için en son koşu."""
    gruplar: dict[tuple, dict] = {}
    for s in sonuclar:
        a = s["ayarlar"]
        if a.get("set") != "yorumlama" or a.get("yontem") != "zincir":
            continue
        llm = _llm(s)
        anahtar = (
            llm.get("model") or "?",
            a.get("etiket") or "",
            llm.get("json_modu") or "",
            llm.get("dusunme") or "",
            not a.get("llm_kontrol_yok"),
            a.get("sinir") or 0,
        )
        if anahtar not in gruplar or _zaman(s) > _zaman(gruplar[anahtar]):
            gruplar[anahtar] = s
    satirlar = [
        "| Model | Etiket | JSON modu | Düşünme | LLM kontrolü | Örnek | Mikro F1 | Tam eşleşme "
        "| Kolay / Orta / Zor | İlk denemede geçerli | Hatalı örnek | Ort. süre (sn) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for anahtar in sorted(gruplar, key=lambda k: (k[0], _zaman(gruplar[k]))):
        s = gruplar[anahtar]
        model, etiket, json_modu, dusunme, llm_kontrol, _ = anahtar
        o = s["ozet"]
        kirilim = o.get("zorluga_gore") or {}
        zorluk = " / ".join(
            _bicim((kirilim.get(z) or {}).get("tam_eslesme_orani")) for z in ("kolay", "orta", "zor")
        )
        ilk = (o.get("dogrulama") or {}).get("ilk_denemede_gecerli_orani")
        satirlar.append(
            f"| {model} | {etiket or '–'} | {json_modu or '–'} | {dusunme or 'varsayılan'} "
            f"| {'açık' if llm_kontrol else 'kapalı'} | {o.get('ornek_sayisi', '–')} "
            f"| {_bicim(o.get('mikro_f1'))} | {_bicim(o.get('tam_eslesme_orani'))} | {zorluk} "
            f"| {_bicim(ilk)} | {o.get('hatali_ornek_sayisi', '–')} | {_bicim(o.get('ortalama_sure_sn'))} |"
        )
    if len(satirlar) == 2:
        return "Henüz yorumlama (zincir) sonucu yok."
    return "\n".join(satirlar)


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.rapor")
    ap.add_argument("--klasor", default=str(SONUC_KLASORU), help="sonuç klasörü")
    ap.add_argument("--model", help="ana tabloda yalnızca bu modelin sonuçları")
    ap.add_argument("--etiket", help="ana tabloda yalnızca bu etiketli sonuçlar")
    ap.add_argument("--cikti", help="tabloları bu dosyaya da yaz (UTF-8)")
    ap.add_argument(
        "--tekrarli", action="store_true", help="bütün koşuların ortalaması ± sapması (ör. --etiket faz3 ile)"
    )
    args = ap.parse_args()

    sonuclar = sonuclari_yukle(args.klasor)
    if not sonuclar:
        print(f"Sonuç bulunamadı: {args.klasor}. Önce deney komutunu çalıştırın.")
        return
    if args.tekrarli:
        metin = "\n".join(
            [
                "## Tekrarlı ölçüm (ortalama ± örneklem standart sapması)",
                "",
                tekrar_tablosu(sonuclar, args.model, args.etiket),
                "",
                "## Senaryo bazında başarı (başarılı tekrar / tekrar)",
                "",
                'Çözülebilir: tam uyumlu program. Çözülemez: açıkça "çözüm yok" demek; çelişki bildiren '
                'yöntemde "küme": bildirilen çelişki kümesi beklenenle aynı.',
                "",
                senaryo_tablosu(sonuclar, args.model, args.etiket),
                "",
            ]
        )
    else:
        metin = "\n".join(
            [
                "## Ana kıyas",
                "",
                ana_tablo(sonuclar, args.model, args.etiket),
                "",
                "## Model bazında yorumlama doğruluğu",
                "",
                model_tablosu(sonuclar),
                "",
            ]
        )
    print(metin)
    if args.cikti:
        Path(args.cikti).write_text(metin, encoding="utf-8")
        print(f"Yazıldı: {args.cikti}")


if __name__ == "__main__":
    main()
