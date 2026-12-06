"""LLM istemci arayüzü: mock (test) ve OpenAI uyumlu (Ollama vb.) uygulamalar."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Callable


class LLMIstemci(ABC):
    """Ajanların bildiği tek LLM arayüzü."""

    @abstractmethod
    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        """Mesajları gönderir, modelin metin cevabını döndürür.

        `json_semasi` verilirse çıktı bu JSON Schema'ya göre kısıtlanır.
        """


class MockIstemci(LLMIstemci):
    """Testler için sahte istemci.

    `cevaplar`: sırayla dönecek metinler listesi ya da (mesajlar, json_semasi) -> metin.
    Her çağrı `self.cagrilar` listesine {"mesajlar", "json_semasi"} olarak kaydedilir.
    """

    def __init__(self, cevaplar: list[str] | Callable[[list[dict], dict | None], str]):
        self.cevaplar = cevaplar
        self.cagrilar: list[dict] = []
        self._sira = 0

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        self.cagrilar.append({"mesajlar": mesajlar, "json_semasi": json_semasi})
        if callable(self.cevaplar):
            return self.cevaplar(mesajlar, json_semasi)
        if self._sira >= len(self.cevaplar):
            raise RuntimeError(
                f"MockIstemci: hazır cevaplar bitti ({len(self.cevaplar)} cevap verilmişti, "
                f"{self._sira + 1}. çağrı geldi). Teste daha fazla cevap ekleyin."
            )
        cevap = self.cevaplar[self._sira]
        self._sira += 1
        return cevap


class LLMBaglantiHatasi(RuntimeError):
    """LLM sunucusuna ulaşılamadı ya da çağrı başarısız oldu."""


class OpenAIUyumluIstemci(LLMIstemci):
    """OpenAI uyumlu uç nokta (Ollama: http://localhost:11434/v1)."""

    def __init__(self, base_url: str, api_key: str, model: str, sicaklik: float = 0.0,
                 zaman_asimi: float = 300.0):
        from openai import OpenAI  # geç içe aktarım: mock modda gerekmesin

        self.base_url = base_url
        self.model = model
        self.sicaklik = sicaklik
        self._istemci = OpenAI(base_url=base_url, api_key=api_key or "yok", timeout=zaman_asimi)

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        import openai

        istek: dict = {"model": self.model, "messages": mesajlar, "temperature": self.sicaklik}
        if json_semasi is not None:
            istek["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "cevap", "schema": json_semasi},
            }
        try:
            yanit = self._istemci.chat.completions.create(**istek)
        except openai.APIConnectionError as e:
            raise LLMBaglantiHatasi(
                f"LLM sunucusuna bağlanılamadı ({self.base_url}). Ollama'nın çalıştığını "
                f"('ollama serve') ve .env içindeki LLM_BASE_URL değerini kontrol edin. Ayrıntı: {e}"
            ) from e
        except openai.NotFoundError as e:
            raise LLMBaglantiHatasi(
                f"'{self.model}' modeli bulunamadı. 'ollama list' ile adı kontrol edin, gerekirse "
                f"'ollama pull {self.model}' çalıştırın. Ayrıntı: {e}"
            ) from e
        except openai.APIError as e:
            raise LLMBaglantiHatasi(
                f"LLM çağrısı başarısız oldu. .env ayarlarını (LLM_MODEL, LLM_API_KEY) ve "
                f"sunucu günlüğünü kontrol edin. Ayrıntı: {e}"
            ) from e
        if not yanit.choices or yanit.choices[0].message.content is None:
            raise LLMBaglantiHatasi("LLM boş cevap döndürdü.")
        return yanit.choices[0].message.content


def istemci_olustur() -> LLMIstemci:
    """.env / ortam değişkenlerine göre istemci kurar."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:  # dotenv yoksa yalnızca ortam değişkenleri kullanılır
        pass
    saglayici = os.environ.get("LLM_SAGLAYICI", "mock").strip().lower()
    if saglayici == "mock":
        return MockIstemci(lambda mesajlar, sema: json.dumps({"kosullar": []}))
    if saglayici == "openai_uyumlu":
        model = os.environ.get("LLM_MODEL", "").strip()
        if not model:
            raise ValueError(
                "LLM_MODEL boş. .env içine model adını yazın (ör. 'ollama list' çıktısındaki ad)."
            )
        return OpenAIUyumluIstemci(
            base_url=os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.environ.get("LLM_API_KEY", "ollama"),
            model=model,
            sicaklik=float(os.environ.get("LLM_SICAKLIK", "0") or 0),
        )
    raise ValueError(f"Bilinmeyen LLM_SAGLAYICI: '{saglayici}'. 'mock' veya 'openai_uyumlu' olmalı.")
