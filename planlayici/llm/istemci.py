"""LLM istemci arayüzü: mock (test) ve OpenAI uyumlu (Ollama vb.) uygulamalar."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Callable

# Yapılandırılmış çıktı modları (.env: LLM_JSON_MODU)
#   sema        : response_format=json_schema → çıktı şemaya göre kısıtlanır (varsayılan)
#   json_object : response_format=json_object → yalnızca "geçerli JSON" garantisi; şemayı
#                 doğrulayıcı denetler. Karmaşık şemada zorlanan küçük modeller için.
#   kapali      : response_format gönderilmez; JSON serbest metinden ayıklanır.
JSON_MODLARI = ("sema", "json_object", "kapali")


class LLMIstemci(ABC):
    """Ajanların bildiği tek LLM arayüzü.

    Sayaçlar (`cagri_sayisi`, `prompt_token`, `cevap_token`, `kesilen_cevap`) deney
    kayıtları içindir; token sayılarını yalnızca sunucu bildirirse doldurur.
    """

    cagri_sayisi: int = 0
    prompt_token: int = 0
    cevap_token: int = 0
    kesilen_cevap: int = 0  # uzunluk sınırına takılıp yarım kalan cevap sayısı

    @abstractmethod
    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        """Mesajları gönderir, modelin metin cevabını döndürür.

        `json_semasi` verilirse çıktı bu JSON Schema'ya göre kısıtlanır.
        """

    def bilgi(self) -> dict:
        """Deney sonuçlarına yazılacak ayarlar. API anahtarı buraya GİRMEZ."""
        return {"saglayici": type(self).__name__}

    def kullanim(self) -> dict:
        """Bu istemciyle yapılan çağrıların toplamı."""
        return {
            "cagri_sayisi": self.cagri_sayisi,
            "prompt_token": self.prompt_token,
            "cevap_token": self.cevap_token,
            "kesilen_cevap": self.kesilen_cevap,
        }


class MockIstemci(LLMIstemci):
    """Testler için sahte istemci.

    `cevaplar`: sırayla dönecek metinler listesi ya da (mesajlar, json_semasi) -> metin.
    Her çağrı `self.cagrilar` listesine {"mesajlar", "json_semasi"} olarak kaydedilir.
    """

    def __init__(self, cevaplar: list[str] | Callable[[list[dict], dict | None], str]):
        self.cevaplar = cevaplar
        self.cagrilar: list[dict] = []
        self._sira = 0

    def bilgi(self) -> dict:
        return {"saglayici": "mock"}

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        self.cagrilar.append({"mesajlar": mesajlar, "json_semasi": json_semasi})
        self.cagri_sayisi += 1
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
    """OpenAI uyumlu uç nokta (Ollama: http://localhost:11434/v1).

    `dusunme`: düşünen (reasoning) modellerde `reasoning_effort` değeri, ör. "none" (kapat),
    "low", "medium", "high". None → gönderilmez, modelin varsayılanı kullanılır.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        sicaklik: float = 0.0,
        zaman_asimi: float = 300.0,
        json_modu: str = "sema",
        dusunme: str | None = None,
    ):
        from openai import OpenAI  # geç içe aktarım: mock modda gerekmesin

        if json_modu not in JSON_MODLARI:
            raise ValueError(
                f"Bilinmeyen LLM_JSON_MODU: '{json_modu}'. Şunlardan biri olmalı: {', '.join(JSON_MODLARI)}"
            )
        self.base_url = base_url
        self.model = model
        self.sicaklik = sicaklik
        self.json_modu = json_modu
        self.dusunme = dusunme or None
        self.son_kullanim: dict | None = None
        self._istemci = OpenAI(base_url=base_url, api_key=api_key or "yok", timeout=zaman_asimi)

    def bilgi(self) -> dict:
        return {
            "saglayici": "openai_uyumlu",
            "model": self.model,
            "base_url": self.base_url,
            "sicaklik": self.sicaklik,
            "json_modu": self.json_modu,
            "dusunme": self.dusunme,
        }

    def _response_format(self, json_semasi: dict | None) -> dict | None:
        if json_semasi is None or self.json_modu == "kapali":
            return None
        if self.json_modu == "json_object":
            return {"type": "json_object"}
        return {"type": "json_schema", "json_schema": {"name": "cevap", "schema": json_semasi}}

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        import openai

        istek: dict = {"model": self.model, "messages": mesajlar, "temperature": self.sicaklik}
        response_format = self._response_format(json_semasi)
        if response_format is not None:
            istek["response_format"] = response_format
        if self.dusunme:
            istek["reasoning_effort"] = self.dusunme
        try:
            yanit = self._istemci.chat.completions.create(**istek)
        except openai.APITimeoutError as e:  # APIConnectionError'ın alt sınıfı, önce yakalanır
            raise LLMBaglantiHatasi(
                "LLM cevabı zaman aşımına uğradı. Model bu makinede çok yavaş olabilir: daha küçük "
                "bir model, düşünmeyi kapatma (LLM_DUSUNME=none) ya da daha uzun süre "
                f"(LLM_ZAMAN_ASIMI_SN) deneyin. Ayrıntı: {e}"
            ) from e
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
        except openai.BadRequestError as e:
            raise LLMBaglantiHatasi(
                "LLM isteği reddetti (400). Sunucu ya da model yapılandırılmış çıktıyı desteklemiyor "
                "olabilir: .env'de LLM_JSON_MODU=json_object (ya da kapali) deneyin. LLM_DUSUNME "
                f"ayarlıysa boş bırakmayı deneyin. Ayrıntı: {e}"
            ) from e
        except openai.APIError as e:
            raise LLMBaglantiHatasi(
                f"LLM çağrısı başarısız oldu. .env ayarlarını (LLM_MODEL, LLM_API_KEY) ve "
                f"sunucu günlüğünü kontrol edin. Ayrıntı: {e}"
            ) from e
        self._sayaclari_guncelle(yanit)
        if not yanit.choices or yanit.choices[0].message.content is None:
            raise LLMBaglantiHatasi("LLM boş cevap döndürdü.")
        return yanit.choices[0].message.content

    def _sayaclari_guncelle(self, yanit) -> None:
        self.cagri_sayisi += 1
        kullanim = getattr(yanit, "usage", None)
        p = getattr(kullanim, "prompt_tokens", None) or 0
        c = getattr(kullanim, "completion_tokens", None) or 0
        self.prompt_token += p
        self.cevap_token += c
        self.son_kullanim = {"prompt_token": p, "cevap_token": c} if kullanim is not None else None
        if yanit.choices and getattr(yanit.choices[0], "finish_reason", None) == "length":
            self.kesilen_cevap += 1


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
            zaman_asimi=float(os.environ.get("LLM_ZAMAN_ASIMI_SN", "300") or 300),
            json_modu=os.environ.get("LLM_JSON_MODU", "sema").strip().lower() or "sema",
            dusunme=os.environ.get("LLM_DUSUNME", "").strip().lower() or None,
        )
    raise ValueError(f"Bilinmeyen LLM_SAGLAYICI: '{saglayici}'. 'mock' veya 'openai_uyumlu' olmalı.")
