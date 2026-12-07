"""Program kalitesi: çözücüden bağımsız ölçütler ve çözücünün kalite aşamasının değerlendirmesi.

    python -m planlayici.degerlendirme.kalite                          # iki bölüm, kalite kapalı / 15 sn
    python -m planlayici.degerlendirme.kalite --sinirlar 1,5,15 --rastgele 10 --cikti kalite.md

Ölçütler (hepsinde düşük iyi):
  derslik_degisimi   dersin kullandığı her ek derslik
  parcali_gun        dersin aynı gündeki her ek bloğu (9-10 ve 14-15 gibi)
  tek_saatlik_parca  iki yanı da boş olan tek ders saati
  grup_boslugu       sınıfın aynı gündeki iki dersi arasındaki boş saatler
  grup_en_yogun_gun  bir sınıfın bir gündeki en çok ders saati
Son ikisini çözücü enazlamıyor; kalite aşamasının yan etkisini görmek için ölçülür.
İlk üçünün toplamı (kalite_cezasi) çözücünün kalite aşamasında enazladığı cezadır
(planlayici/cozucu/cpsat.py). Burada programdan yeniden hesaplanır; çözücüye güvenilmez.

Değerlendirme LLM'siz: her bölümde koşulsuz program ve çözülebilir senaryolar altın koşullarla
çözülür, kalite aşaması kapalı ve açık (her süre sınırıyla) karşılaştırılır. Çözülemez senaryolarda
kalite aşaması çalışmaz; sonucun (durum, çelişki kümesi) aynı kaldığı da denetlenir.

--rastgele N: senaryolardan ayrı bir denetim. Her bölümde, o bölümün yorumlama setinin altın
koşullarından rastgele 3'erli N küme çekilir (sabit tohum); çözülebilenler aynı biçimde ölçülür.
Bölüm 1'de geliştirme seti kullanılır, test seti değil.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from planlayici.alan import Bolum, Program
from planlayici.cozucu import coz
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[2]
BOLUMLER = {
    1: (KOK / "veriler" / "ornek_bolum.json", KOK / "deneyler" / "senaryolar.json"),
    2: (KOK / "veriler" / "ikinci_bolum.json", KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json"),
}
# --rastgele için koşul havuzu: bölümün yorumlama setinin altın koşulları
KOSUL_HAVUZU = {
    1: KOK / "deneyler" / "gelistirme_seti.jsonl",
    2: KOK / "deneyler" / "ikinci_bolum" / "yorumlama_seti.jsonl",
}
OLCUTLER = ("derslik_degisimi", "parcali_gun", "tek_saatlik_parca")


def program_kalitesi(bolum: Bolum, program: Program) -> dict[str, int]:
    """Programın kalite ölçütleri. Bölümde olmayan ders kimlikleri atlanır."""
    ders_ids = {d.id for d in bolum.dersler}
    saatler: dict[tuple[str, str], set[int]] = defaultdict(set)
    derslikler: dict[str, set[str]] = defaultdict(set)
    grup_saatleri: dict[tuple[str, str], set[int]] = defaultdict(set)
    for a in program.atamalar:
        if a.ders_id not in ders_ids:
            continue
        saatler[(a.ders_id, a.gun)].add(a.saat)
        derslikler[a.ders_id].add(a.derslik_id)
        grup_saatleri[(bolum.ders(a.ders_id).grup_id, a.gun)].add(a.saat)

    parcali = tek = 0
    for kume in saatler.values():
        bloklar = sum(1 for s in kume if s - 1 not in kume)
        parcali += max(0, bloklar - 1)
        tek += sum(1 for s in kume if s - 1 not in kume and s + 1 not in kume)
    sonuc = {
        "derslik_degisimi": sum(len(r) - 1 for r in derslikler.values()),
        "parcali_gun": parcali,
        "tek_saatlik_parca": tek,
    }
    sonuc["kalite_cezasi"] = sum(sonuc[o] for o in OLCUTLER)
    sonuc["grup_boslugu"] = sum(max(k) - min(k) + 1 - len(k) for k in grup_saatleri.values())
    sonuc["grup_en_yogun_gun"] = max((len(k) for k in grup_saatleri.values()), default=0)
    return sonuc


def _vakalar(senaryo_yolu: Path) -> tuple[list, list]:
    senaryolar = json.loads(senaryo_yolu.read_text(encoding="utf-8"))
    cozulebilir = [("koşulsuz", [])]
    cozulemez = []
    for s in senaryolar:
        kosullar = kosullari_ayristir(s["beklenen_kosullar"])
        (cozulebilir if s["cozulebilir"] else cozulemez).append((s["id"], kosullar))
    return cozulebilir, cozulemez


def _rastgele_vakalar(bolum: Bolum, havuz_yolu: Path, n: int, tohum: int, zaman_siniri_sn: float) -> list:
    """Havuzdan rastgele 3'erli koşul kümeleri; yalnızca çözülebilenler (kalite kapalıyken)."""
    havuz = [
        k
        for satir in havuz_yolu.read_text(encoding="utf-8").splitlines()
        if satir.strip()
        for k in kosullari_ayristir(json.loads(satir)["beklenen"])
    ]
    rng = random.Random(tohum)
    vakalar = []
    for i in range(n):
        kosullar = rng.sample(havuz, 3)
        if coz(bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn).durum == "cozuldu":
            vakalar.append((f"R{i + 1}", kosullar))
    return vakalar


def degerlendir(
    sinirlar: list[float], zaman_siniri_sn: float = 30.0, rastgele: int = 0, tohum: int = 0
) -> dict:
    """Her bölüm ve vaka için kalite kapalı ve her sınırla açık sonuçlar."""
    kayitlar = []
    cozulemez_ayni = []
    rastgele_ozet = []
    for bolum_no, (veri, senaryo_yolu) in BOLUMLER.items():
        bolum = Bolum.yukle(veri)
        cozulebilir, cozulemez = _vakalar(senaryo_yolu)
        cozulebilir = [(v, k, "senaryo") for v, k in cozulebilir]
        if rastgele:
            ek = _rastgele_vakalar(bolum, KOSUL_HAVUZU[bolum_no], rastgele, tohum, zaman_siniri_sn)
            rastgele_ozet.append({"bolum": bolum_no, "cekilen": rastgele, "cozulebilir": len(ek)})
            cozulebilir += [(v, k, "rastgele") for v, k in ek]
        for vaka, kosullar, kume in cozulebilir:
            ayarlar = [("kapalı", False, 0.0)] + [(f"{s:g} sn", True, s) for s in sinirlar]
            for ad, kalite, sinir in ayarlar:
                c = coz(bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn, kalite=kalite, kalite_siniri_sn=sinir)
                kayit = {"bolum": bolum_no, "kume": kume, "vaka": vaka, "ayar": ad, "durum": c.durum,
                         "sure_sn": c.sure_sn,
                         "kalite_sure_sn": c.kalite_sure_sn, "cozucu_kalite_cezasi": c.kalite_cezasi,
                         "tercih_cezasi": c.ceza}
                if c.program is not None:
                    rapor = denetle(bolum, c.program, kosullar)
                    kayit |= {"gecerli": rapor.gecerli, "zorunlu_uyum": rapor.zorunlu_uyum_orani,
                              **program_kalitesi(bolum, c.program)}
                kayitlar.append(kayit)
        for vaka, kosullar in cozulemez:
            a = coz(bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn)
            b = coz(bolum, kosullar, zaman_siniri_sn=zaman_siniri_sn, kalite=True,
                    kalite_siniri_sn=max(sinirlar, default=5.0))
            cozulemez_ayni.append({"bolum": bolum_no, "vaka": vaka,
                                   "ayni": (a.durum, a.celisen_kosullar) == (b.durum, b.celisen_kosullar)})
    return {"sinirlar": sinirlar, "kayitlar": kayitlar, "cozulemez": cozulemez_ayni, "rastgele": rastgele_ozet}


def _toplam(kayitlar: list[dict], alan: str) -> int | str:
    degerler = [k.get(alan) for k in kayitlar]
    return "–" if any(d is None for d in degerler) else sum(degerler)


def _en_cok(kayitlar: list[dict], alan: str) -> int | str:
    degerler = [k.get(alan) for k in kayitlar]
    return "–" if any(d is None for d in degerler) else max(degerler)


def tablolar(sonuc: dict) -> str:
    ayarlar = ["kapalı"] + [f"{s:g} sn" for s in sonuc["sinirlar"]]
    satirlar = [
        "| Bölüm | Vakalar | Kalite aşaması | Vaka | Geçerli | Kalite cezası | Derslik değişimi | Parçalı gün "
        "| Tek saatlik parça | Grup boşluğu | En yoğun gün | Tercih cezası | Süre ort. / en çok (sn) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    gruplar = list(dict.fromkeys((k["bolum"], k.get("kume", "senaryo")) for k in sonuc["kayitlar"]))
    for bolum_no, kume in sorted(gruplar, key=lambda g: (g[0], g[1] != "senaryo")):
        for ayar in ayarlar:
            ks = [k for k in sonuc["kayitlar"]
                  if (k["bolum"], k.get("kume", "senaryo"), k["ayar"]) == (bolum_no, kume, ayar)]
            sureler = [k["sure_sn"] for k in ks]
            satirlar.append(
                f"| {bolum_no} | {kume} | {ayar} | {len(ks)} | {sum(1 for k in ks if k.get('gecerli'))}/{len(ks)} | "
                + " | ".join(str(_toplam(ks, a)) for a in ("kalite_cezasi", *OLCUTLER, "grup_boslugu"))
                + f" | {_en_cok(ks, 'grup_en_yogun_gun')} | {_toplam(ks, 'tercih_cezasi')}"
                + f" | {sum(sureler) / len(sureler):.1f} / {max(sureler):.1f} |"
            )
    cozulemez = sonuc["cozulemez"]
    satirlar += [
        "",
        f"Çözülemez senaryolarda kalite açıkken durum ve çelişki kümesi aynı: "
        f"{sum(1 for c in cozulemez if c['ayni'])}/{len(cozulemez)}.",
        *(f"Rastgele koşul kümeleri, bölüm {r['bolum']}: {r['cekilen']} küme çekildi, {r['cozulebilir']}'i "
          "çözülebilir (ölçülen bunlar)." for r in sonuc.get("rastgele", [])),
        "",
        "Vaka bazında kalite cezası (derslik / parçalı / tek):",
        "",
        "| Bölüm | Vaka | " + " | ".join(ayarlar) + " |",
        "|---|---|" + "---|" * len(ayarlar),
    ]
    vakalar = list(dict.fromkeys((k["bolum"], k["vaka"]) for k in sonuc["kayitlar"]))
    for bolum_no, vaka in vakalar:
        hucreler = []
        for ayar in ayarlar:
            k = next(k for k in sonuc["kayitlar"] if (k["bolum"], k["vaka"], k["ayar"]) == (bolum_no, vaka, ayar))
            hucreler.append(
                "–" if "kalite_cezasi" not in k
                else f"{k['kalite_cezasi']} ({k['derslik_degisimi']} / {k['parcali_gun']} / {k['tek_saatlik_parca']})"
            )
        satirlar.append(f"| {bolum_no} | {vaka} | " + " | ".join(hucreler) + " |")
    return "\n".join(satirlar)


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.kalite")
    ap.add_argument("--sinirlar", default="15", help="kalite aşaması süre sınırları (sn), virgülle")
    ap.add_argument("--rastgele", type=int, default=0, help="bölüm başına rastgele koşul kümesi sayısı")
    ap.add_argument("--tohum", type=int, default=0, help="rastgele kümeler için tohum")
    ap.add_argument("--cikti", help="tabloyu bu dosyaya da yaz (UTF-8)")
    ap.add_argument("--json", help="ham sonuçları bu JSON dosyasına yaz")
    args = ap.parse_args()
    sonuc = degerlendir([float(s) for s in args.sinirlar.split(",")], rastgele=args.rastgele, tohum=args.tohum)
    metin = tablolar(sonuc)
    print(metin)
    if args.cikti:
        Path(args.cikti).write_text(metin + "\n", encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
