"""Komut satırı: Türkçe isteklerden ders programı üretir.

    python -m planlayici "Ahmet Hoca cuma gelemiyor" "2. sınıflar mümkünse sabah olsun"
    python -m planlayici --kosullar ornek_kosullar.json     # LLM'siz: koşullar doğrudan JSON
    python -m planlayici --kalite "..."                     # program kalitesini de iyileştir
    python -m planlayici --kosullar k.json --kaydet p.json  # programı dosyaya yaz
    python -m planlayici --kosullar yeni.json --onceki p.json  # p.json'daki programı en az değiştirerek güncelle

Çözüm yoksa çelişen her koşul için çözücünün bulduğu en küçük gevşetme de yazılır.
LLM ayarı .env'den okunur (bkz. docs/YEREL_LLM.md). Mock modda LLM boş koşul döndürür.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from planlayici.alan import Bolum, Program
from planlayici.cozucu import coz
from planlayici.cozucu_onerileri import cozucu_onerileri, oneri_cumlesi
from planlayici.degerlendirme.degisim import degisim_satirlari, program_degisimi
from planlayici.kosullar import kosullari_ayristir


def _yazdir_program(bolum: Bolum, program) -> None:
    for g in bolum.gruplar:
        print(f"\n=== {g.ad} ({g.id}) ===")
        print(program.tablo(bolum, g.id))


def _onceki_oku(yol: str, bolum: Bolum) -> Program:
    try:
        program = Program.model_validate_json(Path(yol).read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as e:
        raise SystemExit(f"HATA: önceki program okunamadı: {e}") from None
    except ValidationError as e:
        raise SystemExit(f"HATA: önceki program okunamadı: {yol}: {e.errors()[0]['msg']}") from None
    # Başka bölümün programı sessizce yok sayılmasın ("0 ders değişti" yazardı)
    if not {a.ders_id for a in program.atamalar} & {d.id for d in bolum.dersler}:
        raise SystemExit(f"HATA: {yol} bu bölümün programı değil; --veri doğru mu?")
    return program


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
    ap.add_argument("--kaydet", metavar="DOSYA", help="bulunan programı JSON olarak yaz")
    ap.add_argument(
        "--onceki", metavar="DOSYA",
        help="--kaydet ile yazılmış program: ondan en az uzaklaşan program aranır (bkz. docs/YENIDEN_PLANLAMA.md)",
    )
    args = ap.parse_args()

    bolum = Bolum.yukle(args.veri)
    onceki = _onceki_oku(args.onceki, bolum) if args.onceki else None

    if args.kosullar:
        kosullar = kosullari_ayristir(Path(args.kosullar).read_text(encoding="utf-8"))
        cozum = coz(
            bolum, kosullar, zaman_siniri_sn=args.zaman_siniri, kalite=args.kalite,
            kalite_siniri_sn=args.kalite_siniri, onceki=onceki,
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
                onceki=onceki,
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
        if onceki is not None:
            degisim = program_degisimi(bolum, onceki, cozum.program)
            n = len(degisim["dersler"])
            print(f"\nÖnceki programa göre {n}/{degisim['toplam_ders']} dersin yeri değişti" + (":" if n else "."))
            for s in degisim_satirlari(bolum, degisim):
                print(f"  - {s}")
        if args.kaydet:
            Path(args.kaydet).write_text(cozum.program.model_dump_json(indent=1) + "\n", encoding="utf-8")
            print(f"\nProgram yazıldı: {args.kaydet}")
    elif cozum.durum == "cozumsuz":
        if cozum.temel_kurallar_cozumsuz:
            print("Koşullar olmadan da çözüm yok: bölüm verisini (kapasite, saatler) kontrol edin.")
        else:
            print(f"Çelişen koşullar: {cozum.celisen_kosullar}")
            print("En küçük gevşetmeler (çözücü buldu; birini uygulamak bu çelişkiyi giderir):")
            for o in cozucu_onerileri(bolum, kosullar, cozum.celisen_kosullar):
                print(f"  [{o.kosul}] {oneri_cumlesi(o)}")
        if uzlasma is not None:
            print(f"\n{uzlasma.aciklama}")
            for o in uzlasma.oneriler:
                print(f"  - {o}")


if __name__ == "__main__":
    main()
