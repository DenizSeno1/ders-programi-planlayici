"""Komutların okuduğu dosyalar: bölüm verisi, koşullar, `--kaydet` ile yazılmış program.

Dosya yoksa, bozuksa ya da bölümle uyuşmuyorsa Python'un hata dökümü yerine nedenini yazan tek satırla
çıkılır. UTF-8 BOM'u kabul edilir: Windows PowerShell'in `-Encoding utf8` seçeneği dosyanın başına koyar.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from planlayici.alan import Bolum, Program
from planlayici.kosullar import KOSUL_TIPLERI, Kosul, kosullari_ayristir, referans_hatalari


def _json_oku(yol: str | Path, ad: str):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        neden = "dosya yok"
    except UnicodeDecodeError:
        neden = "UTF-8 değil; dosyayı UTF-8 olarak kaydedin"
    except json.JSONDecodeError as e:
        neden = f"geçerli JSON değil (satır {e.lineno}, sütun {e.colno})"
    except OSError as e:  # ör. dosya yerine klasör verildi, okuma izni yok
        neden = e.strerror or str(e)
    raise SystemExit(f"HATA: {ad} okunamadı: {yol}: {neden}")


def _ilk_sorun(e: ValidationError) -> str:
    """İlk doğrulama hatası ve dosyadaki yeri, ör. "kosullar.0.hedef_id: eksik"."""
    h = e.errors()[0]
    yer = ".".join(str(x) for x in h["loc"] if x not in KOSUL_TIPLERI)
    mesaj = {
        "missing": "eksik",
        "extra_forbidden": "böyle bir alan yok",
        "union_tag_not_found": "'tip' yazılmamış",
        "union_tag_invalid": f"bilinmeyen koşul tipi (olanlar: {', '.join(KOSUL_TIPLERI)})",
    }.get(h["type"], h["msg"].removeprefix("Value error, "))
    return f"{yer}: {mesaj}" if yer else mesaj


def bolum_oku(yol: str | Path) -> Bolum:
    veri = _json_oku(yol, "bölüm verisi")
    try:
        return Bolum.model_validate(veri)
    except ValidationError as e:
        raise SystemExit(f"HATA: bölüm verisi geçersiz: {yol}: {_ilk_sorun(e)}") from None


def kosullari_oku(yol: str | Path, bolum: Bolum) -> list[Kosul]:
    """Koşul listesi ya da `{"kosullar": [...]}`. Bölümle uyuşmayan koşul, panelde olduğu gibi kabul edilmez."""
    veri = _json_oku(yol, "koşul dosyası")
    try:
        kosullar = kosullari_ayristir(veri if isinstance(veri, (list, dict)) else {})
    except ValidationError as e:
        raise SystemExit(f"HATA: koşul dosyası geçersiz: {yol}: {_ilk_sorun(e)}") from None
    for i, k in enumerate(kosullar):
        if hatalar := referans_hatalari(k, bolum):
            raise SystemExit(f"HATA: koşul dosyası bölümle uyuşmuyor: {yol}: [{i}] {k.tip}: {', '.join(hatalar)}")
    return kosullar


def program_oku(yol: str | Path, bolum: Bolum) -> Program:
    veri = _json_oku(yol, "önceki program")
    try:
        program = Program.model_validate(veri)
    except ValidationError as e:
        raise SystemExit(f"HATA: önceki program geçersiz: {yol}: {_ilk_sorun(e)}") from None
    # Başka bölümün programı sessizce yok sayılmasın ("0 ders değişti" yazardı)
    if not {a.ders_id for a in program.atamalar} & {d.id for d in bolum.dersler}:
        raise SystemExit(f"HATA: {yol} bu bölümün programı değil; --veri doğru mu?")
    return program
