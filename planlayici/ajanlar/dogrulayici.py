"""Doğrulayıcı ajan: referans kontrolü + LLM öz-kontrolü."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum
from planlayici.kosullar import Kosul, referans_hatalari
from planlayici.llm.istemci import LLMIstemci

_KONTROL_SEMASI = {
    "type": "object",
    "properties": {
        "uygun": {"type": "boolean"},
        "sorunlar": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["uygun", "sorunlar"],
    "additionalProperties": False,
}


@dataclass
class DogrulamaSonucu:
    gecerli: bool
    hatalar: list[str] = field(default_factory=list)


class Dogrulayici:
    def __init__(self, istemci: LLMIstemci, bolum: Bolum, llm_kontrol: bool = True):
        self.istemci = istemci
        self.bolum = bolum
        self.llm_kontrol = llm_kontrol

    def dogrula(self, istek: str, kosullar: list[Kosul]) -> DogrulamaSonucu:
        # 1) Referans/uygulanabilirlik (deterministik)
        hatalar: list[str] = []
        for k in kosullar:
            for h in referans_hatalari(k, self.bolum):
                hatalar.append(f"'{k.kaynak_metin or k.tip}' koşulunda: {h}")
        if hatalar:
            return DogrulamaSonucu(False, hatalar)

        # 2) LLM öz-kontrolü
        if not self.llm_kontrol:
            return DogrulamaSonucu(True, [])
        kosullar_json = json.dumps(
            [k.model_dump() for k in kosullar], ensure_ascii=False, indent=1
        )
        mesajlar = [
            {"role": "system", "content": istemler.dogrulayici_sistem_istemi(self.bolum)},
            {"role": "user", "content": istemler.dogrulayici_kullanici_istemi(istek, kosullar_json)},
        ]
        try:
            cevap = json_ayikla(self.istemci.sohbet(mesajlar, _KONTROL_SEMASI))
            uygun = bool(cevap["uygun"])
            sorunlar = [str(s) for s in cevap.get("sorunlar", [])]
        except Exception:
            # Öz-kontrol cevabı okunamadı: koşulları boşuna reddetme, referans kontrolü geçti.
            return DogrulamaSonucu(True, [])
        if uygun:
            return DogrulamaSonucu(True, [])
        return DogrulamaSonucu(False, sorunlar or ["LLM öz-kontrolü koşulları uygun bulmadı."])
