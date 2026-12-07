"""Kıyas yöntemi: ders programını yalnızca LLM üretir (ajan zinciri ve çözücü yok).

Kıyasın adil olması için LLM'e de "çözüm yok" deme imkânı verilir: istekler birlikte
sağlanamıyorsa `cozum_var=false` döndürür. Bu imkân olmasaydı çelişkili senaryolarda program
uydurmaya zorlanırdı.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Atama, Bolum, Program
from planlayici.llm.istemci import LLMIstemci


class SadeceLLMCevabi(BaseModel):
    """LLM'den beklenen cevap. Alan sırası bilinçli: önce karar, sonra gerekçe, sonra program."""

    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)

    cozum_var: bool = Field(
        default=True, description="false: istekler temel kurallarla birlikte sağlanamıyor, program yok"
    )
    aciklama: str = Field(default="", description="Kısa açıklama; çözüm yoksa nedeni")
    atamalar: list[Atama] = Field(default_factory=list)


@dataclass
class SadeceLLMSonucu:
    program: Program | None
    ham_cevap: str
    hata: str | None = None
    cozum_yok_dedi: bool = False  # LLM, isteklerin birlikte sağlanamadığını bildirdi
    aciklama: str = ""


def cevap_semasi() -> dict:
    """LLM yapılandırılmış çıktısı için JSON Schema (tüm alanlar zorunlu)."""
    return SadeceLLMCevabi.model_json_schema(mode="serialization")


def program_uret(istemci: LLMIstemci, bolum: Bolum, istekler: list[str]) -> SadeceLLMSonucu:
    mesajlar = [
        {"role": "system", "content": istemler.sadece_llm_sistem_istemi(bolum)},
        {"role": "user", "content": istemler.sadece_llm_kullanici_istemi(istekler)},
    ]
    ham = ""
    try:
        ham = istemci.sohbet(mesajlar, cevap_semasi())
        veri = json_ayikla(ham)
        if isinstance(veri, list):  # yalnızca atama listesi döndüyse
            veri = {"atamalar": veri}
        cevap = SadeceLLMCevabi.model_validate(veri)
    except ValidationError as e:
        return SadeceLLMSonucu(None, ham, f"Program şemaya uymuyor: {e.error_count()} hata. {e.errors()[:3]}")
    except Exception as e:  # ayrıştırılamayan cevap ya da LLM hatası
        return SadeceLLMSonucu(None, ham, f"{type(e).__name__}: {e}")
    if not cevap.cozum_var:
        return SadeceLLMSonucu(None, ham, None, cozum_yok_dedi=True, aciklama=cevap.aciklama)
    if not cevap.atamalar:
        return SadeceLLMSonucu(None, ham, "LLM boş program döndürdü.", aciklama=cevap.aciklama)
    return SadeceLLMSonucu(Program(atamalar=cevap.atamalar), ham, None, aciklama=cevap.aciklama)
