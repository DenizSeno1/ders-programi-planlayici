"""Yorumlama sonucundaki hataları türlerine göre sayar ve listeler (Faz 2 döngüsü için).

Kullanım:
    python -m planlayici.degerlendirme.hatalar                    # en son yorumlama sonucu
    python -m planlayici.degerlendirme.hatalar sonuclar/X.json --ornekler

Türler, dosyadaki tahmin ve altın koşullardan yeniden hesaplanır; bu yüzden bu komuttan önce
kaydedilmiş sonuç dosyalarında da çalışır. Türlerin tanımı: `metrikler.hata_turleri`.

Not: İstemler geliştirme setinin (`--set gelistirme`) hatalarına bakılarak düzeltilir. Test
setinin (`--set yorumlama`) hatalarına bakıp istem değiştirmek skoru iyimser yapar; test seti
yalnızca son istemle bir kez ölçülür (bkz. docs/YAPILACAKLAR.md). Örneklerden hata TÜRÜ
çıkarılır; düzeltme genel kural ya da yeni uydurulmuş örnekle yapılır, set cümlesi istemlere
konmaz.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from planlayici.degerlendirme.calistir import SONUC_KLASORU
from planlayici.degerlendirme.metrikler import HATA_TURLERI, hata_turleri
from planlayici.kosullar import kosullari_ayristir

ACIKLAMALAR = {
    "yanlis_tip": "hedef doğru, koşul tipi yanlış",
    "yanlis_hedef": "tip doğru, hoca/grup/ders yanlış",
    "gun_saat": "tip ve hedef doğru, gün/saat yanlış",
    "zorunlu_tercih": "tip ve hedef doğru, zorunlu/tercih yanlış",
    "deger": "tip ve hedef doğru, sayı/derslik yanlış",
    "eksik_kosul": "istekteki koşul hiç üretilmemiş",
    "fazla_kosul": "istekte olmayan koşul üretilmiş",
}
_ATLA = {"kaynak_metin", "agirlik"}


def analiz_et(veri: dict) -> tuple[Counter, dict[str, list[dict]]]:
    """Sonuç dosyası → (türlere göre toplam, türlere göre örnekler)."""
    toplam: Counter = Counter()
    ornekler: dict[str, list[dict]] = {tur: [] for tur in HATA_TURLERI}
    for o in veri["ornekler"]:
        turler = hata_turleri(kosullari_ayristir(o["tahmin"]), kosullari_ayristir(o["altin"]))
        toplam.update(turler)
        for tur in turler:
            ornekler[tur].append(o)
    return toplam, ornekler


def _sade(kosullar: list[dict]) -> str:
    return json.dumps([{k: v for k, v in x.items() if k not in _ATLA} for x in kosullar], ensure_ascii=False)


def en_son_yorumlama(klasor: str | Path = SONUC_KLASORU) -> Path:
    """Klasördeki en son yorumlama sonucu (test ya da geliştirme seti)."""
    dosyalar = [p for desen in ("yorumlama_*.json", "gelistirme_*.json") for p in Path(klasor).glob(desen)]
    dosyalar.sort(key=lambda p: p.stat().st_mtime)
    if not dosyalar:
        raise SystemExit(f"{klasor} içinde yorumlama sonucu yok. Önce deney komutunu çalıştırın.")
    return dosyalar[-1]


def rapor_metni(yol: Path, veri: dict, ornekleri_yaz: bool = False) -> str:
    toplam, ornekler = analiz_et(veri)
    llm = (veri.get("ortam") or {}).get("llm") or {}
    commit = ((veri.get("ortam") or {}).get("git_commit") or "")[:7]
    n = len(veri["ornekler"])
    tam = sum(1 for o in veri["ornekler"] if o["karsilastirma"]["tam_eslesme"])
    satirlar = [
        f"{yol.name}",
        f"model: {llm.get('model', '-')} | json_modu: {llm.get('json_modu', '-')} | "
        f"düşünme: {llm.get('dusunme') or 'varsayılan'} | commit: {commit or '-'}",
        f"{n} örnek, {tam} tam eşleşme. Hata türleri:",
    ]
    for tur in HATA_TURLERI:
        satirlar.append(f"  {tur:<15} {toplam[tur]:>3}  {ACIKLAMALAR[tur]}")
    if ornekleri_yaz:
        for tur in HATA_TURLERI:
            for o in ornekler[tur]:
                satirlar += [
                    f"\n[{tur}] {o['id']} ({o.get('zorluk') or '-'}): {o['istek']}",
                    f"  altın : {_sade(o['altin'])}",
                    f"  tahmin: {_sade(o['tahmin'])}",
                ]
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.hatalar")
    ap.add_argument("dosya", nargs="?", help="yorumlama sonuç dosyası (varsayılan: en sonuncusu)")
    ap.add_argument("--ornekler", action="store_true", help="her türdeki örnekleri de yaz")
    args = ap.parse_args(argv)
    yol = Path(args.dosya) if args.dosya else en_son_yorumlama()
    print(rapor_metni(yol, json.loads(yol.read_text(encoding="utf-8")), args.ornekler))


if __name__ == "__main__":
    main()
