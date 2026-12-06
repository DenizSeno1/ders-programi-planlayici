"""Uzlaştırıcı ajan: çelişen koşullar -> Türkçe açıklama + uzlaşma önerileri."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum
from planlayici.kosullar import Kosul
from planlayici.llm.istemci import LLMIstemci

_SEMA = {
    "type": "object",
    "properties": {
        "aciklama": {"type": "string"},
        "oneriler": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["aciklama", "oneriler"],
    "additionalProperties": False,
}


@dataclass
class UzlasmaOnerisi:
    aciklama: str
    oneriler: list[str] = field(default_factory=list)


class Uzlastirici:
    def __init__(self, istemci: LLMIstemci, bolum: Bolum):
        self.istemci = istemci
        self.bolum = bolum

    def oner(
        self,
        kosullar: list[Kosul],
        celisen_indeksler: list[int],
        temel_kurallar_cozumsuz: bool = False,
    ) -> UzlasmaOnerisi:
        celisenler = [kosullar[i] for i in celisen_indeksler if 0 <= i < len(kosullar)]
        ciftler = [
            (k.kaynak_metin or k.tip, json.dumps(k.model_dump(), ensure_ascii=False))
            for k in celisenler
        ]
        mesajlar = [
            {"role": "system", "content": istemler.uzlastirici_sistem_istemi(self.bolum)},
            {
                "role": "user",
                "content": istemler.uzlastirici_kullanici_istemi(ciftler, temel_kurallar_cozumsuz),
            },
        ]
        try:
            cevap = json_ayikla(self.istemci.sohbet(mesajlar, _SEMA))
            aciklama = str(cevap.get("aciklama", "")).strip()
            oneriler = [str(o).strip() for o in cevap.get("oneriler", []) if str(o).strip()]
            if aciklama and oneriler:
                return UzlasmaOnerisi(aciklama, oneriler)
        except Exception:
            pass
        return self._yedek(celisenler, temel_kurallar_cozumsuz)

    @staticmethod
    def _yedek(celisenler: list[Kosul], temel_kurallar_cozumsuz: bool) -> UzlasmaOnerisi:
        """LLM çalışmazsa deterministik öneriler."""
        if celisenler:
            aciklama = (
                "Şu koşullar birlikte sağlanamıyor: "
                + "; ".join(f"'{k.kaynak_metin or k.tip}'" for k in celisenler)
                + "."
            )
        else:
            aciklama = "Verilen koşullarla çözüm bulunamadı."
        oneriler = [
            f"'{k.kaynak_metin or k.tip}' koşulu tercihe çevrilebilir veya kaldırılabilir."
            for k in celisenler
        ]
        if temel_kurallar_cozumsuz:
            oneriler.append(
                "Koşullar olmadan bile çözüm yok: derslik kapasitesi, ders saatleri ve hoca "
                "yükü gibi bölüm verisi gözden geçirilmeli."
            )
        return UzlasmaOnerisi(aciklama, oneriler)
