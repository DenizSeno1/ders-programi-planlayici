"""Ajanlar için ortak yardımcılar."""

from __future__ import annotations

import json
import re

_CIT = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)


def json_ayikla(metin: str) -> dict | list:
    """LLM cevabından ilk geçerli JSON nesnesini/listesini çıkarır.

    ```json çitlerini ve baştaki/sondaki açıklama metnini temizler.
    Bulunamazsa ValueError fırlatır.
    """
    adaylar = [metin] + _CIT.findall(metin)
    kod = json.JSONDecoder()
    for aday in adaylar:
        aday = aday.strip()
        # Önce bütün metin, sonra her '{' / '[' konumundan başlayarak dene
        for i, ch in enumerate(aday):
            if ch not in "{[":
                continue
            try:
                nesne, _ = kod.raw_decode(aday[i:])
            except json.JSONDecodeError:
                continue
            return nesne
    raise ValueError("Cevapta geçerli bir JSON bulunamadı.")
