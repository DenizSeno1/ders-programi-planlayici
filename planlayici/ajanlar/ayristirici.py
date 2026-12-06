"""Ayrıştırıcı ajan: Türkçe istek -> koşul listesi (LLM)."""

from __future__ import annotations

from pydantic import ValidationError

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum
from planlayici.kosullar import Kosul, kosullari_ayristir, llm_json_semasi
from planlayici.llm.istemci import LLMIstemci


class AyristirmaHatasi(Exception):
    """LLM cevabı şemaya uygun koşul listesine çevrilemedi."""

    def __init__(self, ham_cevap: str, hatalar: list[str]):
        self.ham_cevap = ham_cevap
        self.hatalar = hatalar
        super().__init__("Cevap ayrıştırılamadı: " + "; ".join(hatalar))


def _pydantic_hatalari(e: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(p) for p in h['loc'])}: {h['msg']}" if h["loc"] else h["msg"]
        for h in e.errors()
    ]


class Ayristirici:
    def __init__(self, istemci: LLMIstemci, bolum: Bolum):
        self.istemci = istemci
        self.bolum = bolum
        self.son_ham_cevap: str = ""

    def ayristir(
        self,
        istek: str,
        geri_bildirim: list[str] | None = None,
        onceki_cevap: str | None = None,
    ) -> list[Kosul]:
        mesajlar = [
            {"role": "system", "content": istemler.ayristirici_sistem_istemi(self.bolum)},
            {"role": "user", "content": istemler.ayristirici_kullanici_istemi(istek)},
        ]
        if geri_bildirim:
            if onceki_cevap is not None:
                mesajlar.append({"role": "assistant", "content": onceki_cevap})
            mesajlar.append(
                {"role": "user", "content": istemler.ayristirici_geri_bildirim_istemi(geri_bildirim)}
            )
        ham = self.istemci.sohbet(mesajlar, llm_json_semasi())
        self.son_ham_cevap = ham
        try:
            kosullar = kosullari_ayristir(json_ayikla(ham))
        except ValidationError as e:
            raise AyristirmaHatasi(ham, _pydantic_hatalari(e)) from e
        except ValueError as e:  # json_ayikla bulamadı
            raise AyristirmaHatasi(ham, [str(e)]) from e
        # kaynak_metin boşsa isteğin kendisi yazılır
        return [k if k.kaynak_metin else k.model_copy(update={"kaynak_metin": istek}) for k in kosullar]
