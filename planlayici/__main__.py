"""Komut satırı: Türkçe isteklerden ders programı üretir.

    python -m planlayici "Ahmet Hoca cuma gelemiyor" "2. sınıflar mümkünse sabah olsun"
    python -m planlayici --kosullar ornek_kosullar.json     # LLM'siz: koşullar doğrudan JSON
    python -m planlayici --kalite "..."                     # program kalitesini de iyileştir

LLM ayarı .env'den okunur (bkz. docs/YEREL_LLM.md). Mock modda LLM boş koşul döndürür.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.cozucu import coz
from planlayici.kosullar import kosullari_ayristir


def _yazdir_program(bolum: Bolum, program) -> None:
    for g in bolum.gruplar:
        print(f"\n=== {g.ad} ({g.id}) ===")
        print(program.tablo(bolum, g.id))


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici", description=__doc__.splitlines()[0])
    ap.add_argument("istekler", nargs="*", help="Türkçe istekler (her biri ayrı tırnak içinde)")
    ap.add_argument("--veri", default="veriler/ornek_bolum.json", help="bölüm verisi JSON")
    ap.add_argument("--kosullar", help="LLM yerine doğrudan koşul JSON dosyası")
    ap.add_argument("--llm-kontrol-yok", action="store_true", help="doğrulayıcının LLM öz-kontrolünü kapat")
    ap.add_argument("--zaman-siniri", type=float, default=30.0, help="çözücü süre sınırı (sn)")
    ap.add_argument(
        "--kalite", action="store_true",
        help="çözümden sonra program kalitesini iyileştir (aynı derslik, toplu saatler; bkz. docs/PROGRAM_KALITESI.md)",
    )
    ap.add_argument("--kalite-siniri", type=float, default=15.0, help="kalite aşamasının süre sınırı (sn)")
    args = ap.parse_args()

    bolum = Bolum.yukle(args.veri)

    if args.kosullar:
        kosullar = kosullari_ayristir(Path(args.kosullar).read_text(encoding="utf-8"))
        cozum = coz(
            bolum, kosullar, zaman_siniri_sn=args.zaman_siniri, kalite=args.kalite,
            kalite_siniri_sn=args.kalite_siniri,
        )
        uzlasma, uyarilar = None, []
    else:
        from planlayici.boru_hatti import planla
        from planlayici.llm.istemci import LLMBaglantiHatasi, komut_istemcisi

        try:
            sonuc = planla(
                args.istekler,
                bolum,
                komut_istemcisi(),
                llm_kontrol=not args.llm_kontrol_yok,
                zaman_siniri_sn=args.zaman_siniri,
                kalite=args.kalite,
                kalite_siniri_sn=args.kalite_siniri,
            )
        except LLMBaglantiHatasi as e:
            raise SystemExit(f"HATA: {e}") from None
        kosullar, cozum, uzlasma, uyarilar = sonuc.kosullar, sonuc.cozum, sonuc.uzlasma, sonuc.uyarilar

    print(f"Koşullar ({len(kosullar)}):")
    for i, k in enumerate(kosullar):
        tur = "zorunlu" if k.zorunlu else f"tercih/{k.agirlik}"
        print(f"  [{i}] {tur:10} {json.dumps(k.model_dump(exclude={'kaynak_metin', 'zorunlu', 'agirlik'}), ensure_ascii=False)}")
    for u in uyarilar:
        print(f"  ! {u}")

    print(f"\nDurum: {cozum.durum}  ({cozum.sure_sn:.1f} sn)")
    if cozum.kalite_cezasi is not None:
        print(f"Kalite cezası: {cozum.kalite_cezasi} (derslik değişimi + parçalı gün + tek saatlik parça)")
    if cozum.program is not None:
        if cozum.saglanmayan_tercihler:
            print(f"Sağlanamayan tercihler: {cozum.saglanmayan_tercihler} (ceza {cozum.ceza})")
        _yazdir_program(bolum, cozum.program)
    elif cozum.durum == "cozumsuz":
        if cozum.temel_kurallar_cozumsuz:
            print("Koşullar olmadan da çözüm yok: bölüm verisini (kapasite, saatler) kontrol edin.")
        else:
            print(f"Çelişen koşullar: {cozum.celisen_kosullar}")
        if uzlasma is not None:
            print(f"\n{uzlasma.aciklama}")
            for o in uzlasma.oneriler:
                print(f"  - {o}")


if __name__ == "__main__":
    main()
