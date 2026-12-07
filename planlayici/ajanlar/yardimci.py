"""Ajanlar için ortak yardımcılar."""

from __future__ import annotations

import json
import re

_CIT = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)
# Düşünen modellerin (Qwen, DeepSeek-R1 vb.) cevaba karışabilen düşünce bölümü
_DUSUNCE = re.compile(r"<(think|thinking)>.*?</\1>", re.DOTALL | re.IGNORECASE)
_KAPANIS = re.compile(r"</(?:think|thinking)>", re.IGNORECASE)
_ACILIS = re.compile(r"<(?:think|thinking)>", re.IGNORECASE)


def dusunceyi_at(metin: str) -> str:
    """<think>...</think> bölümlerini atar.

    Bazı sohbet şablonları açılış etiketini isteme koyar; o zaman cevapta yalnızca kapanış
    etiketi görünür ve son kapanış etiketinden sonrası cevaptır. Kapanmamış bir açılış
    etiketi düşüncenin yarıda kesildiğini gösterir; ondan sonrası cevap sayılmaz.
    """
    metin = _DUSUNCE.sub("", metin)
    metin = _KAPANIS.split(metin)[-1]
    return _ACILIS.split(metin)[0]


def json_ayikla(metin: str) -> dict | list:
    """LLM cevabından ilk geçerli JSON nesnesini/listesini çıkarır.

    Düşünce bölümünü, ```json çitlerini ve baştaki/sondaki açıklama metnini temizler.
    Bulunamazsa ValueError fırlatır.
    """
    metin = dusunceyi_at(metin)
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
