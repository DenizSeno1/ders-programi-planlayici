"""Yeni bir istek gelince programın ne kadarı değişiyor? Önceki programı korumanın ölçümü (LLM'siz).

    python -m planlayici.degerlendirme.yeniden_planlama                     # iki bölüm, 40'ar vaka
    python -m planlayici.degerlendirme.yeniden_planlama --vaka 10 --cikti degisim.md
    python -m planlayici.degerlendirme.yeniden_planlama --gevsetme          # çelişkilerde en küçük gevşetmeler

Vaka: bölümün yorumlama setinin altın koşullarından rastgele dört farklı koşul çekilir (bölüm 1'de
geliştirme seti, test seti değil). İlk üçüyle program kurulur; dördüncüsü sonradan gelen istektir. Dört
koşulla program iki yoldan kurulur:
  baştan   önceki programa bakmadan
  koruyarak  önceki programdan en az uzaklaşarak, coz(..., onceki=program)
Ayarlar panelinkilerdir (kalite aşaması ve zorunlu ipucu açık). İlk üç koşulun ya da dördünün programı
yoksa vaka ölçülmez; kaç tane olduğu yazılır.

Değişen dersleri çözücü değil degisim.py sayar, programın geçerliliğini denetleyici sınar. Koruyan yolun
daha az ders değiştirmesi tasarımın gereğidir: ölçülen, farkın büyüklüğü ve karşılığında kalite ve süre
olarak ne ödendiğidir. Önceki program yeni koşulu zaten sağlıyorsa hiçbir ders değişmez; bu kolay vakalar
ortalamayı düşürdüğü için tablo onlar çıkarılarak da özetlenir.

--gevsetme: çözülemez senaryoların (uzlaşma ölçümünün geliştirme ve test setleri) altın koşullarında çelişen
her koşul için çözücünün önerisi (planlayici/cozucu_onerileri.py). Önerinin çözdüğü tanım gereğidir; burada
görülen, kaç koşulda bir gevşetme bulunduğu, ne olduğu ve ne kadar sürdüğüdür.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.cozucu import coz
from planlayici.degerlendirme.degisim import program_degisimi
from planlayici.degerlendirme.denetleyici import denetle, kosul_saglaniyor_mu
from planlayici.degerlendirme.kalite import BOLUMLER, KOSUL_HAVUZU, program_kalitesi
from planlayici.kosullar import Kosul, kanonik, kosullari_ayristir, referans_hatalari

TOHUM = 100
YOLLAR = ("baştan", "koruyarak")


def kosul_havuzu(bolum_no: int, bolum: Bolum) -> list[Kosul]:
    """Bölümün setindeki birbirinden farklı altın koşullar, setteki sırayla."""
    havuz: dict = {}
    for satir in KOSUL_HAVUZU[bolum_no].read_text(encoding="utf-8").splitlines():
        if satir.strip():
            for k in kosullari_ayristir(json.loads(satir)["beklenen"]):
                if not referans_hatalari(k, bolum):
                    havuz.setdefault(kanonik(k), k)
    return list(havuz.values())


def vaka_olc(bolum_no: int, sira: int, kosullar: list[Kosul]) -> dict:
    """Son koşul sonradan gelir: öncekilerle kurulan program iki yoldan güncellenir."""
    bolum = Bolum.yukle(BOLUMLER[bolum_no][0])
    ortak = {"kalite": True, "zorunlu_ipucu": True}
    kayit = {"bolum": bolum_no, "vaka": sira, "yeni_kosul": kosullar[-1].model_dump(), "durum": "olculdu"}
    onceki = coz(bolum, kosullar[:-1], **ortak)
    if onceki.program is None:
        return kayit | {"durum": f"önceki program yok ({onceki.durum})"}
    kayit["zaten_saglaniyor"] = kosul_saglaniyor_mu(kosullar[-1], bolum, onceki.program)
    kayit["onceki_kalite_cezasi"] = onceki.kalite_cezasi
    for yol in YOLLAR:
        c = coz(bolum, kosullar, **ortak, onceki=onceki.program if yol == "koruyarak" else None)
        if c.program is None:
            return kayit | {"durum": f"yeni program yok ({c.durum})"}
        degisim = program_degisimi(bolum, onceki.program, c.program)
        rapor = denetle(bolum, c.program, kosullar)
        kayit[yol] = {
            **{a: degisim[a] for a in (
                "saati_degisen_ders", "dersligi_degisen_ders", "tasinan_saat", "dersligi_degisen_saat")},
            "kalite_cezasi": program_kalitesi(bolum, c.program)["kalite_cezasi"],
            "tercih_cezasi": c.ceza,
            "gecerli": rapor.gecerli and rapor.zorunlu_uyum_orani == 1,
            "kanitli": c.degisim_kanitli,
            "sure_sn": c.sure_sn,
        }
    return kayit


def degerlendir(vaka: int = 40, tohum: int = TOHUM, isci: int = 4, bolumler=tuple(BOLUMLER)) -> dict:
    isler = []
    for bolum_no in bolumler:
        havuz = kosul_havuzu(bolum_no, Bolum.yukle(BOLUMLER[bolum_no][0]))
        rng = random.Random(tohum)
        isler += [(bolum_no, i + 1, rng.sample(havuz, 4)) for i in range(vaka)]
    if isci > 1:
        with ProcessPoolExecutor(isci) as havuz_:
            kayitlar = list(havuz_.map(vaka_olc, *zip(*isler)))
    else:
        kayitlar = [vaka_olc(*i) for i in isler]
    return {"vaka": vaka, "tohum": tohum, "kayitlar": kayitlar}


def _ort(degerler) -> str:
    return f"{statistics.fmean(degerler):.1f}"


def _satir(bolum_no: int, ad: str, yol: str, kayitlar: list[dict]) -> str:
    ks = [k[yol] for k in kayitlar]
    ders = [k["saati_degisen_ders"] for k in ks]
    kalite = [k["kalite_cezasi"] for k in ks]
    sure = [k["sure_sn"] for k in ks]
    return (
        f"| {bolum_no} | {ad} ({len(ks)}) | {yol} | {_ort(ders)} / {statistics.median(ders):g} / {max(ders)} "
        f"| {_ort([k['dersligi_degisen_ders'] for k in ks])} | {_ort([k['tasinan_saat'] for k in ks])} "
        f"| {_ort([k['dersligi_degisen_saat'] for k in ks])} "
        f"| {_ort(kalite)} / {max(kalite)} | {sum(k['tercih_cezasi'] for k in ks)} | {_ort(sure)} / {max(sure):.1f} |"
    )


def tablolar(sonuc: dict) -> str:
    satirlar = [
        "| Bölüm | Vakalar | Yol | Saati değişen ders (ort. / ortanca / en çok) | Yalnızca dersliği değişen (ort.) "
        "| Taşınan saat (ort.) | Dersliği değişen saat (ort.) | Kalite cezası (ort. / en çok) "
        "| Tercih cezası (toplam) | Süre ort. / en çok (sn) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    notlar = []
    for bolum_no in dict.fromkeys(k["bolum"] for k in sonuc["kayitlar"]):
        hepsi = [k for k in sonuc["kayitlar"] if k["bolum"] == bolum_no]
        olculen = [k for k in hepsi if k["durum"] == "olculdu"]
        if not olculen:
            notlar.append(f"- Bölüm {bolum_no}: ölçülebilen vaka yok.")
            continue
        gereken = [k for k in olculen if not k["zaten_saglaniyor"]]
        for ad, ks in (("hepsi", olculen), ("önceki program yetmeyenler", gereken)):
            if ks:
                satirlar += [_satir(bolum_no, ad, yol, ks) for yol in YOLLAR]
        bolum = Bolum.yukle(BOLUMLER[bolum_no][0])
        dagilim = Counter(k["koruyarak"]["saati_degisen_ders"] for k in olculen)
        atlanan = Counter(k["durum"] for k in hepsi if k["durum"] != "olculdu")
        kosular = [k[yol] for k in olculen for yol in YOLLAR]
        notlar.append(
            f"- Bölüm {bolum_no} ({len(bolum.dersler)} ders): {len(hepsi)} vaka çekildi, {len(olculen)} tanesi ölçüldü"
            + (f" ({', '.join(f'{n} vakada {d}' for d, n in atlanan.items())})" if atlanan else "")
            + f". Önceki program {len(olculen) - len(gereken)} vakada yeni koşulu zaten sağlıyordu. "
            "Koruyarak saati değişen ders → vaka: " + ", ".join(f"{d} → {n}" for d, n in sorted(dagilim.items()))
            + f". Geçerli program {sum(k['gecerli'] for k in kosular)}/{len(kosular)}; en az değişiklik "
            f"{sum(k['koruyarak']['kanitli'] for k in olculen)}/{len(olculen)} vakada kanıtlandı."
        )
    return "\n".join([*satirlar, "", *notlar])


# --- Çelişkilerde en küçük gevşetme ------------------------------------------------------------------


def gevsetmeleri_olc() -> list[dict]:
    from planlayici.cozucu_onerileri import cozucu_onerileri
    from planlayici.degerlendirme.uzlasma import BOLUM_VERISI, SETLER, senaryolari_yukle

    kayitlar = []
    for set_adi in SETLER:
        for s in senaryolari_yukle(set_adi):
            bolum = Bolum.yukle(BOLUM_VERISI[s["bolum"]])
            kosullar = kosullari_ayristir(s["beklenen_kosullar"])
            cozum = coz(bolum, kosullar)
            baslangic = time.monotonic()
            oneriler = cozucu_onerileri(bolum, kosullar, cozum.celisen_kosullar)
            kayitlar.append({
                "set": set_adi, "id": s["id"], "bolum": s["bolum"], "sure_sn": time.monotonic() - baslangic,
                "oneriler": [o.sozluk() | {"eski_kosul": kosullar[o.kosul].model_dump()} for o in oneriler],
            })
    return kayitlar


def gevsetme_tablosu(kayitlar: list[dict]) -> str:
    from planlayici.demo import kosul_aciklamasi
    from planlayici.degerlendirme.uzlasma import BOLUM_VERISI

    satirlar = ["| Senaryo | Çelişen koşul | Çözücünün önerisi | En küçük olduğu |", "|---|---|---|---|"]
    for k in kayitlar:
        bolum = Bolum.yukle(BOLUM_VERISI[k["bolum"]])
        for o in k["oneriler"]:
            eski = kosullari_ayristir([o["eski_kosul"]])[0]
            kanit = "–" if o["yeni_kosul"] is None else "kanıtlandı" if o["kanitli"] else "kanıtlanamadı"
            satirlar.append(f"| {k['id']} | {kosul_aciklamasi(eski, bolum)} | {o['metin'].rstrip('.')} | {kanit} |")
    oneriler = [o for k in kayitlar for o in k["oneriler"]]
    cozen = [o for o in oneriler if o["durum"] == "cozuyor"]
    sureler = [k["sure_sn"] for k in kayitlar]
    return "\n".join([
        *satirlar,
        "",
        f"{len(kayitlar)} senaryoda çelişen {len(oneriler)} koşulun {len(cozen)} tanesinde yeten bir gevşetme bulundu "
        f"({sum(o['kanitli'] for o in cozen)} tanesinde en küçük olduğu kanıtlandı). En az bir gevşetme bulunan senaryo: "
        f"{sum(any(o['durum'] == 'cozuyor' for o in k['oneriler']) for k in kayitlar)}/{len(kayitlar)}. "
        f"Senaryo başına süre ortalama {statistics.fmean(sureler):.1f}, en çok {max(sureler):.1f} sn.",
    ])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.yeniden_planlama")
    ap.add_argument("--vaka", type=int, default=40, help="bölüm başına vaka")
    ap.add_argument("--tohum", type=int, default=TOHUM, help="vakaların tohumu")
    ap.add_argument("--isci", type=int, default=4, help="aynı anda çalışan süreç; sonucu değiştirmez, süreleri etkiler")
    ap.add_argument("--gevsetme", action="store_true", help="çelişkili senaryolarda en küçük gevşetmeleri ölç")
    ap.add_argument("--cikti", help="tabloyu bu dosyaya da yaz (UTF-8)")
    ap.add_argument("--json", help="ham sonuçları bu JSON dosyasına yaz")
    args = ap.parse_args(argv)
    if args.gevsetme:
        sonuc = gevsetmeleri_olc()
        metin = gevsetme_tablosu(sonuc)
    else:
        sonuc = degerlendir(args.vaka, args.tohum, args.isci)
        metin = tablolar(sonuc)
    print(metin)
    if args.cikti:
        Path(args.cikti).write_text(metin + "\n", encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(sonuc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
