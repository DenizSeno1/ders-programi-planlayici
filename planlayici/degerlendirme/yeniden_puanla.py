"""Altın etiket düzeltilince kayıtlı yorumlama sonuçlarını LLM'i yeniden koşturmadan yeniden puanlar.

    python -m planlayici.degerlendirme.yeniden_puanla --etiket faz3,faz4          # neyin değişeceğini göster
    python -m planlayici.degerlendirme.yeniden_puanla --etiket faz3,faz4 --yaz    # sonuç dosyalarını güncelle

Her yorumlama sonucunda (yorumlama, gelistirme, yorumlama2 setleri) örneklerin kayıtlı altın koşulları
setin şu anki dosyasıyla (deneyler/...) karşılaştırılır. Karşılaştırma kanonik yazımla yapılır; yalnızca
ağırlığı ya da kaynak metni değişen etiket puanı değiştirmez.

- Altını değişen örnekte modelin tahmini aynı kalır; tahmin yeni altınla yeniden karşılaştırılır.
- Setten çıkarılan örnek sonuçtan da çıkarılır.
- Sete yeni eklenen örneğin tahmini yoktur; komut bunları listeler, onlar için ölçüm yeniden koşulmalı.

Özetteki puanlar (tam eşleşme oranı, mikro F1, hata türleri, zorluk kırılımı, varsa anlamsal oran)
yeniden hesaplanır. --yaz verilmezse hiçbir dosya değişmez. --yaz ile dosyalar yerinde güncellenir ve
dosyaya bir "yeniden_puanlama" kaydı eklenir (tarih, değişen ve çıkarılan örnekler, önceki oran). Sonra
rapor komutları yeni sayıları verir.

Senaryo setlerinin etiketi değişirse bu komut yetmez: senaryo ölçümleri yeniden koşulmalı
(bkz. docs/ETIKET_KONTROLU.md).
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.degerlendirme.anlamsal import anlamsal_karsilastir, sonuc_bolumu
from planlayici.degerlendirme.calistir import _dict_listesi, _dogrulama_ozeti, _ortalama
from planlayici.degerlendirme.metrikler import yorumlama_karsilastir, yorumlama_ozeti
from planlayici.kosullar import kanonik, kosullari_ayristir

# yorumlama_ozeti'nin ürettiği, puana bağlı özet alanları
PUAN_ALANLARI = (
    "ornek_sayisi",
    "mikro_precision",
    "mikro_recall",
    "mikro_f1",
    "tam_eslesme_orani",
    "tip_ve_hedef_eslesen",
    "hata_turleri",
    "zorluga_gore",
)


def set_altinlari(yol: Path) -> dict[str, list]:
    """Set dosyasındaki (JSONL) her örneğin şu anki altın koşulları: kimlik → koşul listesi."""
    altinlar = {}
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        if satir.strip():
            kayit = json.loads(satir)
            altinlar[kayit["id"]] = kosullari_ayristir(kayit["beklenen"])
    return altinlar


def _imza(kosullar: list) -> list[str]:
    return sorted(kanonik(k) for k in kosullar)


def yeniden_puanla(sonuc: dict, altinlar: dict[str, list], bolum: Bolum | None) -> dict:
    """Bir yorumlama sonucunu şu anki altın etiketlerle yeniden puanlar (sonuç bellekte güncellenir).

    Döndürdüğü kayıt: değişen, çıkarılan ve sette olup sonuçta olmayan örnekler; önceki ve yeni tam
    eşleşme oranı.
    """
    degisen, cikan, kalan = [], [], []
    for o in sonuc["ornekler"]:
        if o["id"] not in altinlar:
            cikan.append(o["id"])
            continue
        yeni = altinlar[o["id"]]
        if _imza(kosullari_ayristir(o["altin"])) != _imza(yeni):
            degisen.append(o["id"])
            tahmin = kosullari_ayristir(o["tahmin"])
            karsilastirma = yorumlama_karsilastir(tahmin, yeni)
            if "anlamsal_tam_eslesme" in o["karsilastirma"] and bolum is not None:
                karsilastirma |= anlamsal_karsilastir(tahmin, yeni, bolum)
            o["altin"] = _dict_listesi(yeni)
            o["karsilastirma"] = karsilastirma
        kalan.append(o)

    olculen = {o["id"] for o in sonuc["ornekler"]}
    # --sinir ile koşulan sonuçta setin yalnızca ilk N örneği vardır; eksik sayılmaz
    eksik = [] if sonuc["ayarlar"].get("sinir") else sorted(set(altinlar) - olculen)

    ozet = sonuc["ozet"]
    onceki = ozet.get("tam_eslesme_orani")
    if degisen or cikan:
        sonuc["ornekler"] = kalan
        yeni_ozet = yorumlama_ozeti(kalan)
        for alan in PUAN_ALANLARI:
            ozet[alan] = yeni_ozet[alan]
        if "anlamsal_tam_eslesme_orani" in ozet:
            ozet["anlamsal_tam_eslesme_orani"] = _ortalama(
                [1.0 if o["karsilastirma"].get("anlamsal_tam_eslesme") else 0.0 for o in kalan]
            )
        if cikan:
            ozet["hatali_ornek_sayisi"] = sum(1 for o in kalan if o.get("hata"))
            ozet["ortalama_sure_sn"] = _ortalama([o["sure_sn"] for o in kalan if "sure_sn" in o])
            dogrulama = _dogrulama_ozeti(kalan)
            if dogrulama is not None:
                ozet["dogrulama"] = dogrulama
    return {
        "degisen": degisen,
        "cikan": cikan,
        "eksik": eksik,
        "onceki_oran": onceki,
        "yeni_oran": ozet.get("tam_eslesme_orani"),
    }


def _ort(degerler: list[float]) -> str:
    if len(degerler) == 1:
        return f"{degerler[0]:.2f}"
    return f"{statistics.fmean(degerler):.2f} ± {statistics.stdev(degerler):.2f}"


def ozet_tablosu(kayitlar: list[tuple[dict, dict]]) -> str:
    """(sonuç, yeniden_puanla kaydı) çiftlerini (set, model, öz-kontrol) gruplarına ayırır."""
    gruplar: dict[tuple, list[tuple[dict, dict]]] = defaultdict(list)
    for s, r in kayitlar:
        llm = (s.get("ortam") or {}).get("llm") or {}
        a = s["ayarlar"]
        gruplar[(a["set"], llm.get("model") or "?", "kapalı" if a.get("llm_kontrol_yok") else "açık")].append((s, r))
    satirlar = [
        "| Set | Model | Öz-kontrol | Koşu | Altını değişen örnekler | Tam eşleşme (önce) | Tam eşleşme (sonra) |",
        "|---|---|---|---|---|---|---|",
    ]
    for (set_adi, model, kontrol), liste in sorted(gruplar.items()):
        degisen = sorted({i for _, r in liste for i in r["degisen"] + r["cikan"]})
        satirlar.append(
            f"| {set_adi} | {model} | {kontrol} | {len(liste)} | {', '.join(degisen) or '–'} "
            f"| {_ort([r['onceki_oran'] for _, r in liste])} | {_ort([r['yeni_oran'] for _, r in liste])} |"
        )
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> list[tuple[dict, dict]]:
    from planlayici.degerlendirme.__main__ import SETLER, YORUMLAMA_SETLERI
    from planlayici.degerlendirme.calistir import SONUC_KLASORU
    from planlayici.degerlendirme.rapor import _etiket_uyar, sonuclari_yukle

    ap = argparse.ArgumentParser(
        prog="python -m planlayici.degerlendirme.yeniden_puanla",
        description="Altın etiket düzeltilince kayıtlı yorumlama sonuçlarını yeniden puanlar.",
    )
    ap.add_argument("--klasor", default=str(SONUC_KLASORU), help="sonuç klasörü")
    ap.add_argument("--etiket", help="yalnızca bu etiketli sonuçlar; virgülle birden çok (ör. faz3,faz4)")
    ap.add_argument("--yaz", action="store_true", help="sonuç dosyalarını yerinde güncelle")
    args = ap.parse_args(argv)

    altinlar: dict[str, dict] = {}
    bolumler: dict[str, Bolum] = {}
    kayitlar: list[tuple[dict, dict]] = []
    yazilan = 0
    for s in sonuclari_yukle(args.klasor):
        a = s["ayarlar"]
        if a.get("set") not in YORUMLAMA_SETLERI or a.get("yontem") != "zincir" or not _etiket_uyar(s, args.etiket):
            continue
        if a["set"] not in altinlar:
            altinlar[a["set"]] = set_altinlari(SETLER[a["set"]])
            bolumler[a["set"]] = sonuc_bolumu(s)
        r = yeniden_puanla(s, altinlar[a["set"]], bolumler[a["set"]])
        kayitlar.append((s, r))
        if args.yaz and (r["degisen"] or r["cikan"]):
            dosya = Path(args.klasor) / s.pop("_dosya")
            s.setdefault("yeniden_puanlama", []).append({
                "tarih": datetime.now().isoformat(timespec="seconds"),
                "degisen": r["degisen"],
                "cikan": r["cikan"],
                "onceki_tam_eslesme_orani": r["onceki_oran"],
            })
            dosya.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
            yazilan += 1

    if not kayitlar:
        print("Yorumlama sonucu bulunamadı.")
        return kayitlar
    print(ozet_tablosu(kayitlar))
    eksik = sorted({(s["ayarlar"]["set"], i) for s, r in kayitlar for i in r["eksik"]})
    if eksik:
        print("\nSette olup sonuçlarda olmayan örnekler (bunlar için ölçüm yeniden koşulmalı): "
              + ", ".join(f"{set_adi}/{i}" for set_adi, i in eksik))
    degisen_dosya = sum(1 for _, r in kayitlar if r["degisen"] or r["cikan"])
    if args.yaz:
        print(f"\n{yazilan} sonuç dosyası güncellendi.")
    elif degisen_dosya:
        print(f"\n{degisen_dosya} sonuç dosyası değişecek. Güncellemek için --yaz ekleyin.")
    else:
        print("\nKayıtlı sonuçların altın etiketleri setlerle aynı; değişecek bir şey yok.")
    return kayitlar


if __name__ == "__main__":
    main()
