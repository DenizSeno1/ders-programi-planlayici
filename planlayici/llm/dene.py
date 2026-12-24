"""Bağlantı testi: python -m planlayici.llm.dene

Üç adım: (1) serbest Türkçe cevap, (2) JSON şemalı küçük istek, (3) ayrıştırıcı ajanın gerçek
istemiyle örnek bir isteğin koşula çevrilmesi. Süreleri ve token sayılarını yazdırır; bağlam
penceresi için öneri verir.
"""

import time
from pathlib import Path

from planlayici.llm.istemci import LLMBaglantiHatasi, MockIstemci, istemci_olustur

KOK = Path(__file__).resolve().parents[2]
# Test setinde (deneyler/) OLMAYAN bir cümle: bağlantı testi ölçümü etkilemesin
ORNEK_ISTEK = "Mehmet Hoca perşembe günleri gelemiyor."
BEKLENEN = {
    "tip": "zaman_yasak", "hedef_turu": "hoca", "hedef_id": "H3",
    "gunler": ["Perşembe"], "saatler": None, "zorunlu": True,
}


def _token(istemci) -> str:
    k = getattr(istemci, "son_kullanim", None)
    return f", {k['prompt_token']} + {k['cevap_token']} token" if k else ""


def _adimlar(istemci) -> None:
    t = time.perf_counter()
    cevap = istemci.sohbet([{"role": "user", "content": "Türkiye'nin başkenti neresidir? Kısa cevap ver."}])
    print(f"1) Serbest cevap ({time.perf_counter() - t:.2f} sn{_token(istemci)}): {cevap}")

    sema = {
        "type": "object",
        "properties": {"sehir": {"type": "string"}, "nufus_milyon": {"type": "number"}},
        "required": ["sehir", "nufus_milyon"],
        "additionalProperties": False,
    }
    t = time.perf_counter()
    cevap = istemci.sohbet(
        [{"role": "user", "content": "Ankara hakkında JSON ver: sehir ve yaklaşık nüfus (milyon)."}], sema
    )
    print(f"2) Şemalı cevap ({time.perf_counter() - t:.2f} sn{_token(istemci)}): {cevap}")

    from planlayici.ajanlar.ayristirici import AyristirmaHatasi, Ayristirici
    from planlayici.alan import Bolum
    from planlayici.kosullar import kanonik, kosullari_ayristir

    bolum = Bolum.yukle(KOK / "veriler" / "ornek_bolum.json")
    t = time.perf_counter()
    try:
        kosullar = Ayristirici(istemci, bolum).ayristir(ORNEK_ISTEK)
    except AyristirmaHatasi as e:
        print(f"3) Ayrıştırıcı ({time.perf_counter() - t:.2f} sn): cevap koşula çevrilemedi: {e}")
        print(f"   Ham cevap: {e.ham_cevap[:500]}")
    else:
        sade = [k.model_dump(exclude={"kaynak_metin", "agirlik"}) for k in kosullar]
        print(f"3) Ayrıştırıcı ({time.perf_counter() - t:.2f} sn{_token(istemci)}): '{ORNEK_ISTEK}' -> {sade}")
        if not isinstance(istemci, MockIstemci):
            dogru = [kanonik(k) for k in kosullar] == [kanonik(kosullari_ayristir([BEKLENEN])[0])]
            print("   Beklenen koşulla:", "AYNI" if dogru else "FARKLI (model/istemleri gözden geçirin)")

    son = getattr(istemci, "son_kullanim", None)
    if son and son["prompt_token"]:
        print(
            f"\nAyrıştırıcı istemi {son['prompt_token']} token. Bağlam penceresi bunun en az iki katı "
            "olmalı (öneri: 8192). Ollama'da OLLAMA_CONTEXT_LENGTH=8192 ya da uygulama ayarlarındaki "
            "'Context length'. Bkz. docs/YEREL_LLM.md"
        )
    if istemci.kesilen_cevap:
        print(
            f"UYARI: {istemci.kesilen_cevap} cevap uzunluk sınırında kesildi. Bağlam penceresini "
            "büyütün ya da düşünmeyi kapatın (LLM_DUSUNME=none)."
        )


def main() -> None:
    try:
        istemci = istemci_olustur()
    except ValueError as e:
        print(f"HATA: {e}")
        raise SystemExit(1) from None
    print("Ayarlar:", istemci.bilgi())
    if isinstance(istemci, MockIstemci):
        print("UYARI: mock modda çalışıyor; gerçek LLM'e bağlanılmadı (.env: LLM_SAGLAYICI).")
    try:
        _adimlar(istemci)
    except LLMBaglantiHatasi as e:
        print(f"\nHATA: {e}")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
