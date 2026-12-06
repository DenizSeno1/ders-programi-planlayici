"""Bağlantı testi: python -m planlayici.llm.dene"""

import time

from planlayici.llm.istemci import MockIstemci, istemci_olustur


def main() -> None:
    istemci = istemci_olustur()
    if isinstance(istemci, MockIstemci):
        print("UYARI: mock modda çalışıyor; gerçek LLM'e bağlanılmadı (.env: LLM_SAGLAYICI).")
    t = time.perf_counter()
    cevap = istemci.sohbet([{"role": "user", "content": "Türkiye'nin başkenti neresidir? Kısa cevap ver."}])
    print(f"Serbest cevap ({time.perf_counter() - t:.2f} sn): {cevap}")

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
    print(f"Şemalı cevap ({time.perf_counter() - t:.2f} sn): {cevap}")


if __name__ == "__main__":
    main()
