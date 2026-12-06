"""Deney komutu: yöntemleri test setleri üzerinde ölçer, sonucu sonuclar/ altına yazar.

    python -m planlayici.degerlendirme --set yorumlama --yontem zincir
    python -m planlayici.degerlendirme --set senaryo   --yontem zincir
    python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm
    python -m planlayici.degerlendirme --set senaryo   --yontem altin      # üst sınır (LLM'siz)

Yöntemler:
  zincir      LLM ajanları + CP-SAT çözücü (bu projenin yöntemi)
  sadece_llm  programı doğrudan LLM yazar (kıyas)
  altin       altın koşullar doğrudan çözücüye verilir: kusursuz yorumlamada ulaşılabilecek
              üst sınır; çözücünün ve senaryo etiketlerinin doğruluğunu da sınar
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.degerlendirme.calistir import (
    degerlendir_senaryolar,
    degerlendir_yorumlama,
    sonucu_kaydet,
)
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[2]
SETLER = {
    "yorumlama": KOK / "deneyler" / "yorumlama_seti.jsonl",
    "senaryo": KOK / "deneyler" / "senaryolar.json",
}


def _kirp(set_adi: str, sinir: int | None) -> Path:
    """--sinir verilirse setin ilk N örneğini geçici dosyaya yazar (yavaş LLM'de hızlı deneme)."""
    yol = SETLER[set_adi]
    if not sinir:
        return yol
    metin = yol.read_text(encoding="utf-8")
    if set_adi == "yorumlama":
        icerik = "\n".join([s for s in metin.splitlines() if s.strip()][:sinir])
    else:
        icerik = json.dumps(json.loads(metin)[:sinir], ensure_ascii=False)
    gecici = Path(tempfile.mkdtemp()) / yol.name
    gecici.write_text(icerik, encoding="utf-8")
    return gecici


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme")
    ap.add_argument("--set", choices=list(SETLER), required=True)
    ap.add_argument("--yontem", choices=["zincir", "sadece_llm", "altin"], required=True)
    ap.add_argument("--veri", default=str(KOK / "veriler" / "ornek_bolum.json"))
    ap.add_argument("--sinir", type=int, help="yalnızca ilk N örnek")
    ap.add_argument("--llm-kontrol-yok", action="store_true", help="doğrulayıcının LLM öz-kontrolünü kapat")
    ap.add_argument("--zaman-siniri", type=float, default=30.0, help="çözücü süre sınırı (sn)")
    args = ap.parse_args()

    bolum = Bolum.yukle(args.veri)
    set_yolu = _kirp(args.set, args.sinir)
    llm_kontrol = not args.llm_kontrol_yok

    if args.yontem in ("zincir", "sadece_llm"):
        from planlayici.llm.istemci import istemci_olustur

        istemci = istemci_olustur()

    if args.set == "yorumlama":
        if args.yontem != "zincir":
            ap.error("yorumlama seti yalnızca --yontem zincir ile ölçülür (sadece_llm koşul üretmez)")
        from planlayici.boru_hatti import isteklerden_kosullar

        sonuc = degerlendir_yorumlama(
            set_yolu,
            lambda istek: isteklerden_kosullar([istek], bolum, istemci, llm_kontrol=llm_kontrol)[0],
        )
    else:
        if args.yontem == "zincir":
            from planlayici.boru_hatti import planla

            def yontem(istekler):
                s = planla(istekler, bolum, istemci, llm_kontrol=llm_kontrol, zaman_siniri_sn=args.zaman_siniri)
                return s.cozum.program, s.kosullar

        elif args.yontem == "sadece_llm":
            from planlayici.sadece_llm.uretici import program_uret

            def yontem(istekler):
                return program_uret(istemci, bolum, istekler).program, []

        else:  # altin
            from planlayici.cozucu import coz

            altinlar = {
                tuple(s["istekler"]): kosullari_ayristir(s["beklenen_kosullar"])
                for s in json.loads(set_yolu.read_text(encoding="utf-8"))
            }

            def yontem(istekler):
                kosullar = altinlar[tuple(istekler)]
                return coz(bolum, kosullar, zaman_siniri_sn=args.zaman_siniri).program, kosullar

        sonuc = degerlendir_senaryolar(set_yolu, bolum, yontem)

    sonuc["ayarlar"] = {k: v for k, v in vars(args).items()}
    yol = sonucu_kaydet(sonuc, f"{args.set}_{args.yontem}")
    print(json.dumps(sonuc["ozet"], ensure_ascii=False, indent=2))
    print(f"\nAyrıntılı sonuç: {yol}")


if __name__ == "__main__":
    main()
