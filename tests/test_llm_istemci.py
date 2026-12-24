"""LLM istemcisi testleri: ayarlar, istek gövdesi, sayaçlar, hata eşleme (gerçek LLM yok)."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import openai
import pytest

from planlayici.llm.istemci import (
    LLMBaglantiHatasi,
    MockIstemci,
    OpenAIUyumluIstemci,
    istemci_olustur,
    komut_istemcisi,
)

SEMA = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]}


def _yanit(icerik='{"a": 1}', bitis="stop", prompt=120, cevap=8):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=icerik), finish_reason=bitis)],
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=cevap),
    )


class _SahteCompletions:
    def __init__(self, yanitlar):
        self.yanitlar = list(yanitlar)
        self.istekler: list[dict] = []

    def create(self, **istek):
        self.istekler.append(istek)
        sonraki = self.yanitlar.pop(0)
        if isinstance(sonraki, Exception):
            raise sonraki
        return sonraki


def _istemci(yanitlar, **ayar) -> tuple[OpenAIUyumluIstemci, _SahteCompletions]:
    ist = OpenAIUyumluIstemci("http://localhost:11434/v1", "ollama", "model-x", **ayar)
    sahte = _SahteCompletions(yanitlar)
    ist._istemci = SimpleNamespace(chat=SimpleNamespace(completions=sahte))
    return ist, sahte


def test_json_modlari_istek_govdesi():
    ist, sahte = _istemci([_yanit()] * 4)
    ist.sohbet([{"role": "user", "content": "x"}], SEMA)
    assert sahte.istekler[-1]["response_format"]["type"] == "json_schema"
    assert sahte.istekler[-1]["response_format"]["json_schema"]["schema"] == SEMA
    ist.sohbet([{"role": "user", "content": "x"}])  # şema yoksa response_format yok
    assert "response_format" not in sahte.istekler[-1]
    assert "reasoning_effort" not in sahte.istekler[-1]  # düşünme ayarı verilmedi

    ist, sahte = _istemci([_yanit()], json_modu="json_object", dusunme="none")
    ist.sohbet([{"role": "user", "content": "x"}], SEMA)
    assert sahte.istekler[0]["response_format"] == {"type": "json_object"}
    assert sahte.istekler[0]["reasoning_effort"] == "none"

    ist, sahte = _istemci([_yanit()], json_modu="kapali")
    ist.sohbet([{"role": "user", "content": "x"}], SEMA)
    assert "response_format" not in sahte.istekler[0]

    with pytest.raises(ValueError, match="LLM_JSON_MODU"):
        OpenAIUyumluIstemci("http://x/v1", "k", "m", json_modu="yanlis")


def test_sayaclar_ve_kesilen_cevap():
    ist, _ = _istemci([_yanit(prompt=100, cevap=10), _yanit(bitis="length", prompt=50, cevap=5)])
    ist.sohbet([{"role": "user", "content": "x"}])
    assert ist.son_kullanim == {"prompt_token": 100, "cevap_token": 10}
    ist.sohbet([{"role": "user", "content": "x"}])
    assert ist.kullanim() == {"cagri_sayisi": 2, "prompt_token": 150, "cevap_token": 15, "kesilen_cevap": 1}


def test_bilgi_api_anahtarini_icermez():
    ist, _ = _istemci([], dusunme="low", sicaklik=0.0)
    bilgi = ist.bilgi()
    assert bilgi["model"] == "model-x" and bilgi["dusunme"] == "low" and bilgi["json_modu"] == "sema"
    assert "ollama" not in json.dumps(bilgi)  # API anahtarı ("ollama") sonuç dosyasına girmez


def test_hata_eslemeleri():
    class Reddedildi(openai.BadRequestError):
        def __init__(self):
            Exception.__init__(self, "400 response_format desteklenmiyor")

    class ZamanAsimi(openai.APITimeoutError):
        def __init__(self):
            Exception.__init__(self, "timeout")

    ist, _ = _istemci([Reddedildi()])
    with pytest.raises(LLMBaglantiHatasi, match="LLM_JSON_MODU=json_object"):
        ist.sohbet([{"role": "user", "content": "x"}], SEMA)
    ist, _ = _istemci([ZamanAsimi()])
    with pytest.raises(LLMBaglantiHatasi, match="zaman aşımı"):
        ist.sohbet([{"role": "user", "content": "x"}])
    ist, _ = _istemci([_yanit(icerik=None)])
    with pytest.raises(LLMBaglantiHatasi, match="boş cevap"):
        ist.sohbet([{"role": "user", "content": "x"}])


def test_istemci_olustur_ayarlari_okur(monkeypatch):
    monkeypatch.setenv("LLM_SAGLAYICI", "openai_uyumlu")
    monkeypatch.setenv("LLM_MODEL", "qwen-deneme")
    monkeypatch.setenv("LLM_JSON_MODU", "json_object")
    monkeypatch.setenv("LLM_DUSUNME", "None")
    monkeypatch.setenv("LLM_ZAMAN_ASIMI_SN", "42")
    ist = istemci_olustur()
    assert isinstance(ist, OpenAIUyumluIstemci)
    assert (ist.model, ist.json_modu, ist.dusunme) == ("qwen-deneme", "json_object", "none")
    monkeypatch.setenv("LLM_JSON_MODU", "")
    monkeypatch.setenv("LLM_DUSUNME", "")
    ist = istemci_olustur()
    assert ist.json_modu == "sema" and ist.dusunme is None


def test_mock_sayac_ve_bilgi():
    ist = MockIstemci(["a", "b"])
    ist.sohbet([])
    ist.sohbet([])
    assert ist.kullanim()["cagri_sayisi"] == 2
    assert ist.bilgi() == {"saglayici": "mock"}


@pytest.fixture
def ollama(monkeypatch):
    """Tek modelli küçük bir sahte Ollama; sistemde çalışmayan bir vekil sunucu (proxy) tanımlı."""

    class Isleyici(BaseHTTPRequestHandler):
        def _yanit(self, kod, veri):
            govde = json.dumps(veri).encode()
            self.send_response(kod)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)

        def do_GET(self):
            self._yanit(200, {"object": "list", "data": [{"id": "gemma4:12b", "object": "model"}]})

        def do_POST(self):
            model = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
            if model == "GEMMA4:12B":  # listede böyle yazmıyor ama sunucu tanıyor
                self._yanit(200, {"id": "1", "object": "chat.completion", "created": 0, "model": model, "choices": []})
            else:
                self._yanit(404, {"error": {"message": f"model '{model}' not found"}})

        def log_message(self, *_):
            pass

    for ad in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(ad, "http://127.0.0.1:9")
    for ad in ("NO_PROXY", "no_proxy", "LLM_KAYIT"):
        monkeypatch.delenv(ad, raising=False)
    s = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_SAGLAYICI", "openai_uyumlu")
    monkeypatch.setenv("LLM_MODEL", "gemma4:12b")
    monkeypatch.setenv("LLM_BASE_URL", f"http://localhost:{s.server_address[1]}/v1")
    yield s
    s.shutdown()
    s.server_close()


def test_yerel_sunucuya_vekil_sunucu_olsa_da_ulasilir(ollama):
    from planlayici.panel import islemler

    komut_istemcisi()  # hata vermez
    assert islemler._http_json(os.environ["LLM_BASE_URL"] + "/models")["data"][0]["id"] == "gemma4:12b"


def test_komut_istemcisi_sorunu_tek_cumleyle_soyler(ollama, monkeypatch, capsys):
    monkeypatch.setenv("LLM_MODEL", "GEMMA4:12B")
    assert komut_istemcisi().kullanim()["cagri_sayisi"] == 0  # deneme çağrısı sayaca yazılmaz
    monkeypatch.setenv("LLM_MODEL", "olmayan:1b")
    with pytest.raises(SystemExit, match="HATA: 'olmayan:1b' modeli bulunamadı.*gemma4:12b"):
        komut_istemcisi()
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LLM_KAYIT", "oynat")
    with pytest.raises(SystemExit, match="(?s)HATA: LLM sunucusuna bağlanılamadı.*yalnızca panel"):
        komut_istemcisi()
    monkeypatch.setenv("LLM_MODEL", "")
    with pytest.raises(SystemExit, match="HATA: LLM_MODEL boş"):
        komut_istemcisi()
    monkeypatch.setenv("LLM_SAGLAYICI", "mock")
    assert isinstance(komut_istemcisi(), MockIstemci)
    assert "LLM_SAGLAYICI=mock" in capsys.readouterr().err
