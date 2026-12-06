"""Kıyas yöntemi: ders programını yalnızca LLM üretir (ajan zinciri ve çözücü yok)."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import ValidationError

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum, Program
from planlayici.llm.istemci import LLMIstemci


@dataclass
class SadeceLLMSonucu:
    program: Program | None
    ham_cevap: str
    hata: str | None = None


def program_uret(istemci: LLMIstemci, bolum: Bolum, istekler: list[str]) -> SadeceLLMSonucu:
    mesajlar = [
        {"role": "system", "content": istemler.sadece_llm_sistem_istemi(bolum)},
        {"role": "user", "content": istemler.sadece_llm_kullanici_istemi(istekler)},
    ]
    ham = ""
    try:
        ham = istemci.sohbet(mesajlar, Program.model_json_schema())
        veri = json_ayikla(ham)
        if isinstance(veri, list):
            veri = {"atamalar": veri}
        return SadeceLLMSonucu(Program.model_validate(veri), ham, None)
    except ValidationError as e:
        return SadeceLLMSonucu(None, ham, f"Program şemaya uymuyor: {e.error_count()} hata. {e.errors()[:3]}")
    except Exception as e:  # ayrıştırılamayan cevap ya da LLM hatası
        return SadeceLLMSonucu(None, ham, f"{type(e).__name__}: {e}")
