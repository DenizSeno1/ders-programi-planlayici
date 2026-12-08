"""Uzlaşma önerilerinin ölçümü: LLM'in önerilerinin kaçı çelişkiyi gerçekten çözüyor?

    python -m planlayici.degerlendirme.uzlasma --set gelistirme                 # istem burada ayarlanır
    python -m planlayici.degerlendirme.uzlasma --set test --tekrar 3 --etiket uzlasma-v1 --model gemma4:12b

Setler:
  gelistirme  deneyler/uzlasma_gelistirme.json (UG1–UG5). İstem yalnızca bunlara bakılarak ayarlanır.
  test        ana deneyin çözülemez senaryoları: S1–S4 (ilk bölüm) ve ES1–ES3 (ikinci bölüm).
              İstem dondurulduktan sonra bir kez koşulur.

Her senaryoda altın koşullar çözücüye verilir; çözücünün bulduğu en küçük çelişen küme uzlaştırıcıya
gider. Yorumlama hatası karışmasın diye LLM'in çıkardığı koşullar kullanılmaz. Koşulların kaynak
metni senaryonun istek cümlesidir (zincirde uzlaştırıcı isteği de böyle görür). Uzlaştırıcının her
yapısal önerisi koşullara uygulanıp yeniden çözülür (planlayici/oneri_denetimi.py).

Ölçütler (önerinin durumu: cozuyor / cozmuyor / belirsiz / gecersiz / denetlenemez):
  cozen_orani                    çözen öneri / bütün öneriler
  gecerli_yapi_orani             çözücüye verilebilen öneri / bütün öneriler
  en_az_bir_cozen_orani          en az bir önerisi çözen koşu / bütün koşular (yedeğe düşen koşu çözmemiş sayılır)
  en_az_bir_cozen_degistir_orani aynı, ama yalnızca koşulu silmeden ya da tercihe çevirmeden
                                 değiştirerek çözen öneriler sayılır
Her tekrar ayrı dosyaya yazılır: sonuclar/uzlasma_<set>[_<etiket>]_<zaman>.json.
Tablo: python -m planlayici.degerlendirme.rapor --uzlasma
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from planlayici.ajanlar.uzlastirici import EYLEMLER, Uzlastirici
from planlayici.alan import Bolum
from planlayici.cozucu import coz
from planlayici.degerlendirme.calistir import sonucu_kaydet
from planlayici.kosullar import Kosul, kosullari_ayristir
from planlayici.oneri_denetimi import DURUMLAR, denetim_ozeti, onerileri_denetle

KOK = Path(__file__).resolve().parents[2]
BOLUM_VERISI = {1: KOK / "veriler" / "ornek_bolum.json", 2: KOK / "veriler" / "ikinci_bolum.json"}
# Set → (senaryo dosyası, bölüm). Bölümü None olan dosyada her senaryo kendi "bolum" alanını taşır.
SETLER = {
    "gelistirme": ((KOK / "deneyler" / "uzlasma_gelistirme.json", None),),
    "test": (
        (KOK / "deneyler" / "senaryolar.json", 1),
        (KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json", 2),
    ),
}


def senaryolari_yukle(set_adi: str) -> list[dict]:
    """Setin çözülemez senaryoları, her biri bölüm numarasıyla."""
    liste = []
    for yol, bolum_no in SETLER[set_adi]:
        for s in json.loads(yol.read_text(encoding="utf-8")):
            if s.get("cozulebilir") is False:
                liste.append({**s, "bolum": s.get("bolum", bolum_no)})
    return liste


def kaynakli_kosullar(senaryo: dict, bolum: Bolum) -> list[Kosul]:
    """Altın koşullar; kaynak metin olarak sıradaki istek cümlesi (istek ve koşul sayısı eşitse)."""
    kosullar = kosullari_ayristir(senaryo["beklenen_kosullar"])
    istekler = senaryo.get("istekler") or []
    if len(istekler) == len(kosullar):
        return [k.model_copy(update={"kaynak_metin": i.strip().rstrip(".")}) for k, i in zip(kosullar, istekler)]
    from planlayici.demo import kosul_aciklamasi

    return [k.model_copy(update={"kaynak_metin": kosul_aciklamasi(k, bolum)}) for k in kosullar]


def senaryo_olc(senaryo: dict, bolum: Bolum, istemci, zaman_siniri_sn: float = 10.0) -> dict:
    kosullar = kaynakli_kosullar(senaryo, bolum)
    cozum = coz(bolum, kosullar, zaman_siniri_sn=30.0)
    kayit = {"id": senaryo["id"], "bolum": senaryo["bolum"], "celisen_kosullar": cozum.celisen_kosullar,
             "beklenen_celiski": senaryo.get("beklenen_celiski")}
    if cozum.durum != "cozumsuz" or not cozum.celisen_kosullar:
        return kayit | {"hata": f"Altın koşullarla beklenmeyen çözücü sonucu: {cozum.durum}", "kaynak": None,
                        "aciklama": "", "oneriler": [], "ozet": denetim_ozeti([])}
    baslangic = time.monotonic()
    u = Uzlastirici(istemci, bolum).oner(kosullar, cozum.celisen_kosullar, cozum.temel_kurallar_cozumsuz)
    llm_sure = time.monotonic() - baslangic
    denetim_sure = onerileri_denetle(bolum, kosullar, u.degisiklikler, zaman_siniri_sn=zaman_siniri_sn)
    return kayit | {
        "hata": None,
        # LLM cevabı kullanılamazsa uzlaştırıcı kural tabanlı yedeğe düşer; yedekte yapısal öneri yoktur
        "kaynak": "llm" if u.degisiklikler else "kural",
        "aciklama": u.aciklama,
        "oneriler": [d.sozluk() for d in u.degisiklikler],
        "ozet": denetim_ozeti(u.degisiklikler),
        "llm_sure_sn": round(llm_sure, 2),
        "denetim_sure_sn": round(denetim_sure, 2),
    }


def ozetle(kayitlar: list[dict]) -> dict:
    """Koşuların (senaryo × tekrar) özeti. Yedeğe düşen koşunun önerisi yok sayılır, koşusu sayılır."""
    kosu = len(kayitlar)
    llm = [k for k in kayitlar if k.get("kaynak") == "llm"]
    oneriler = [o for k in llm for o in k["oneriler"]]
    say = Counter(o["durum"] for o in oneriler)

    def cozer(k: dict, eylem: str | None = None) -> bool:
        return any(o["durum"] == "cozuyor" and eylem in (None, o["eylem"]) for o in k["oneriler"])

    oran = lambda pay, payda: pay / payda if payda else None  # noqa: E731
    senaryolar: dict[str, dict] = {}
    for k in kayitlar:
        s = senaryolar.setdefault(k["id"], {"kosu": 0, "oneri": 0, "cozen": 0, "en_az_bir_cozen": 0})
        s["kosu"] += 1
        s["oneri"] += len(k["oneriler"])
        s["cozen"] += sum(o["durum"] == "cozuyor" for o in k["oneriler"])
        s["en_az_bir_cozen"] += cozer(k)
    return {
        "kosu_sayisi": kosu,
        "senaryo_sayisi": len(senaryolar),
        "yedege_dusen": kosu - len(llm),
        "oneri_sayisi": len(oneriler),
        "kosu_basina_oneri": oran(len(oneriler), len(llm)),
        "durumlar": {d: say.get(d, 0) for d in DURUMLAR},
        "cozen_orani": oran(say["cozuyor"], len(oneriler)),
        "gecerli_yapi_orani": oran(len(oneriler) - say["gecersiz"] - say["denetlenemez"], len(oneriler)),
        "en_az_bir_cozen_orani": oran(sum(cozer(k) for k in kayitlar), kosu),
        "en_az_bir_cozen_degistir_orani": oran(sum(cozer(k, "degistir") for k in kayitlar), kosu),
        "eylemler": {
            e: {"toplam": sum(o["eylem"] == e for o in oneriler),
                "cozen": sum(o["eylem"] == e and o["durum"] == "cozuyor" for o in oneriler)}
            for e in EYLEMLER
        },
        "senaryo_bazinda": senaryolar,
        "ortalama_llm_sure_sn": statistics.fmean(k["llm_sure_sn"] for k in llm) if llm else None,
    }


def main() -> None:
    from planlayici.degerlendirme.__main__ import ortam_bilgisi
    from planlayici.llm.istemci import istemci_olustur

    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme.uzlasma")
    ap.add_argument("--set", choices=list(SETLER), required=True)
    ap.add_argument("--model", help="LLM modeli (varsayılan: .env'deki LLM_MODEL)")
    ap.add_argument("--tekrar", type=int, default=1, help="her tekrar ayrı dosyaya yazılır")
    ap.add_argument("--etiket", help="deneyi adlandırır (ör. uzlasma-v1); dosya adına ve kayda girer")
    ap.add_argument("--zaman-siniri", type=float, default=10.0, help="öneri başına çözücü süre sınırı (sn)")
    ap.add_argument("--sinir", type=int, help="yalnızca ilk N senaryo (hızlı deneme)")
    args = ap.parse_args()
    if args.tekrar < 1:
        ap.error("--tekrar en az 1 olmalı")
    if args.model:  # .env'deki değerin önüne geçer (load_dotenv var olanı ezmez)
        os.environ["LLM_MODEL"] = args.model
    senaryolar = senaryolari_yukle(args.set)[: args.sinir or None]
    bolumler = {no: Bolum.yukle(yol) for no, yol in BOLUM_VERISI.items()}

    for no in range(1, args.tekrar + 1):
        istemci = istemci_olustur()  # her tekrarda yeni: kullanım sayaçları koşu başına tutulur
        print(f"\n=== {args.set} · tekrar {no}/{args.tekrar} · {istemci.bilgi().get('model')}")
        kayitlar = []
        for s in senaryolar:
            k = senaryo_olc(s, bolumler[s["bolum"]], istemci, args.zaman_siniri)
            kayitlar.append(k)
            durumlar = ", ".join(f"{o['eylem'] or '-'}:{o['durum']}" for o in k["oneriler"]) or k["hata"] or "-"
            print(f"{k['id']:4s} {k['kaynak'] or '-':5s} {durumlar}")
        sonuc = {
            "ayarlar": {**vars(args), "set": f"uzlasma-{args.set}", "yontem": "uzlastirici", "tekrar_no": no},
            "ortam": ortam_bilgisi(istemci) | {"llm_kullanim": istemci.kullanim()},
            "ozet": ozetle(kayitlar),
            "senaryolar": kayitlar,
        }
        ad = f"uzlasma_{args.set}"
        if args.etiket:
            ad += "_" + re.sub(r"[^\w.-]+", "-", args.etiket).strip("-")
        yol = sonucu_kaydet(sonuc, ad)
        o = sonuc["ozet"]
        print(
            f"{o['oneri_sayisi']} öneri, {o['durumlar']['cozuyor']} çözen; en az bir çözen koşu: "
            f"{o['en_az_bir_cozen_orani']:.2f}; yedeğe düşen: {o['yedege_dusen']} → {yol}"
        )


if __name__ == "__main__":
    main()
