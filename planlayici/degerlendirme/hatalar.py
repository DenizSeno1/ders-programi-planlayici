"""Yorumlama sonucundaki hataları türlerine göre sayar ve listeler (Faz 2 döngüsü için).

Kullanım:
    python -m planlayici.degerlendirme.hatalar                    # en son yorumlama sonucu
    python -m planlayici.degerlendirme.hatalar sonuclar/X.json --ornekler
    python -m planlayici.degerlendirme.hatalar --atlanan --etiket faz3,faz4   # atılan koşullar

Türler, dosyadaki tahmin ve altın koşullardan yeniden hesaplanır; bu yüzden bu komuttan önce
kaydedilmiş sonuç dosyalarında da çalışır. Türlerin tanımı: `metrikler.hata_turleri`.

`--atlanan`, klasördeki zincir sonuçlarında doğrulayıcının attığı koşulları ("Koşul atlandı"
uyarıları) set, model ve öz-kontrol ayarına göre sayar. Bölümde olmayan bir kimlik, bölümdeki tek
bir kimliğin başı kırpılmış hâliyse (EH7 yerine H7) ayrıca sayılır (Faz 4, GENELLEME.md).

Not: İstemler geliştirme setinin (`--set gelistirme`) hatalarına bakılarak düzeltilir. Test
setinin (`--set yorumlama`) hatalarına bakıp istem değiştirmek skoru iyimser yapar; test seti
yalnızca son istemle bir kez ölçülür (bkz. docs/YAPILACAKLAR.md). Örneklerden hata TÜRÜ
çıkarılır; düzeltme genel kural ya da yeni uydurulmuş örnekle yapılır, set cümlesi istemlere
konmaz.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath

from planlayici.alan import Bolum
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


# Boru hattının uyarısı: "Koşul atlandı (<kaynak metin>): <referans hataları, '; ' ile>"
_ATLANDI = re.compile(r"^Koşul atlandı \((?P<metin>.*)\): (?P<nedenler>.*)$", re.S)
_BILINMEYEN = re.compile(r"(hoca|grup|ders|derslik) '([^']+)' bölümde yok")


def atlanan_kosullar(uyarilar: list[str] | None) -> list[dict]:
    """Uyarılardan atılan koşullar: [{"metin", "nedenler", "kimlikler": [(tür, kimlik), ...]}].

    `kimlikler` bölümde bulunamayan referanslar; koşul başka bir nedenle atıldıysa (blok bölünmüyor,
    derslik uygun değil) boştur.
    """
    sonuc = []
    for u in uyarilar or []:
        m = _ATLANDI.match(u)
        if m:
            sonuc.append({
                "metin": m["metin"],
                "nedenler": m["nedenler"],
                "kimlikler": _BILINMEYEN.findall(m["nedenler"]),
            })
    return sonuc


def bolum_kimlikleri(bolum: Bolum) -> dict[str, set[str]]:
    return {
        "hoca": {h.id for h in bolum.hocalar},
        "grup": {g.id for g in bolum.gruplar},
        "ders": {d.id for d in bolum.dersler},
        "derslik": {r.id for r in bolum.derslikler},
    }


def basi_kirpik(tur: str, kimlik: str, gecerli: dict[str, set[str]]) -> bool:
    """Bilinmeyen kimlik, bölümdeki tek bir kimliğin başı kırpılmış hâli mi (EH7 yerine H7)?"""
    return sum(1 for g in gecerli.get(tur, ()) if g != kimlik and g.endswith(kimlik)) == 1


def _sonucun_verisi(ayarlar: dict) -> Path:
    """Sonucun koşulduğu bölüm verisi. Kayıtlı yol başka makinenin olabilir: dosya adı bu repoda aranır."""
    from planlayici.degerlendirme.__main__ import KOK, SET_VERISI, VARSAYILAN_VERI

    if ayarlar.get("veri"):
        yol = KOK / "veriler" / PureWindowsPath(ayarlar["veri"]).name
        if yol.exists():
            return yol
    return SET_VERISI.get(ayarlar.get("set"), VARSAYILAN_VERI)


def atlama_tablosu(sonuclar: list[dict]) -> str:
    """Zincir sonuçlarında atılan koşullar; set, model ve öz-kontrol ayarına göre koşu başına ortalama."""
    gruplar: dict[tuple[str, str, str], list[tuple[int, int, int]]] = defaultdict(list)
    kimlikler: dict[Path, dict[str, set[str]]] = {}
    for s in sonuclar:
        a = s["ayarlar"]
        if a.get("yontem") != "zincir" or a.get("sinir"):
            continue
        veri = _sonucun_verisi(a)
        if veri not in kimlikler:
            kimlikler[veri] = bolum_kimlikleri(Bolum.yukle(veri))
        atilan = kimlikten = kirpik = 0
        for kayit in s.get("ornekler") or s.get("senaryolar") or []:
            for k in atlanan_kosullar((kayit.get("ek") or {}).get("uyarilar")):
                atilan += 1
                if k["kimlikler"]:
                    kimlikten += 1
                    if all(basi_kirpik(t, i, kimlikler[veri]) for t, i in k["kimlikler"]):
                        kirpik += 1
        model = ((s.get("ortam") or {}).get("llm") or {}).get("model") or "?"
        oz_kontrol = "kapalı" if a.get("llm_kontrol_yok") else "açık"
        gruplar[(a["set"], model, oz_kontrol)].append((atilan, kimlikten, kirpik))
    if not gruplar:
        return "Zincir sonucu yok."
    satirlar = [
        "| Set | Model | Öz-kontrol | Koşu | Atılan koşul (koşu başına) | Bilinmeyen kimlik yüzünden "
        "| Kimliğin başı kırpılmış (EH7 → H7) |",
        "|---|---|---|---|---|---|---|",
    ]
    for anahtar in sorted(gruplar):
        k = gruplar[anahtar]
        ort = [statistics.fmean(x[i] for x in k) for i in range(3)]
        satirlar.append(f"| {' | '.join(anahtar)} | {len(k)} | {ort[0]:.1f} | {ort[1]:.1f} | {ort[2]:.1f} |")
    return "\n".join(satirlar)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.hatalar")
    ap.add_argument("dosya", nargs="?", help="yorumlama sonuç dosyası (varsayılan: en sonuncusu)")
    ap.add_argument("--ornekler", action="store_true", help="her türdeki örnekleri de yaz")
    ap.add_argument("--atlanan", action="store_true",
                    help="klasördeki zincir sonuçlarında doğrulayıcının attığı koşulları say")
    ap.add_argument("--etiket", help="--atlanan ile: yalnızca bu etiket(ler), ör. faz3,faz4")
    ap.add_argument("--klasor", default=str(SONUC_KLASORU), help="--atlanan ile: sonuç klasörü")
    args = ap.parse_args(argv)
    if args.atlanan:
        from planlayici.degerlendirme.rapor import sonuclari_yukle

        etiketler = {e.strip() for e in args.etiket.split(",")} if args.etiket else None
        sonuclar = [s for s in sonuclari_yukle(args.klasor)
                    if etiketler is None or s["ayarlar"].get("etiket") in etiketler]
        print(atlama_tablosu(sonuclar))
        return
    yol = Path(args.dosya) if args.dosya else en_son_yorumlama()
    print(rapor_metni(yol, json.loads(yol.read_text(encoding="utf-8")), args.ornekler))


if __name__ == "__main__":
    main()
