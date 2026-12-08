"""Etkileşimli panel: tarayıcıda istek yazıp programı görmek, koşullarla oynamak, sonuçlara bakmak.

    python -m planlayici.panel                # http://127.0.0.1:8765 açılır
    python -m planlayici.panel --port 9000    # başka port
    python -m planlayici.panel --acma         # tarayıcıyı kendiliğinden açma

LLM'siz kipler (senaryoların altın koşulları, elle kurulan koşullar) model olmadan çalışır. LLM ile
planlamak için Ollama açık olmalı; ayarlar .env'den okunur (bkz. docs/PANEL.md, docs/YEREL_LLM.md).
"""

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from planlayici.degerlendirme.calistir import SONUC_KLASORU
from planlayici.panel import islemler
from planlayici.panel.sunucu import PanelSunucusu


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.panel", description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765, help="port (doluysa sonraki 9 port denenir)")
    ap.add_argument(
        "--host", default="127.0.0.1", help="dinlenecek adres; varsayılan yalnızca bu bilgisayar"
    )
    ap.add_argument("--acma", action="store_true", help="tarayıcıyı kendiliğinden açma")
    ap.add_argument("--sonuclar", default=str(SONUC_KLASORU), help="deney sonuçlarının klasörü")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    sunucu = None
    for port in range(args.port, args.port + 10):
        try:
            sunucu = PanelSunucusu((args.host, port), Path(args.sonuclar))
            break
        except OSError:
            continue
    if sunucu is None:
        ap.error(f"{args.port}–{args.port + 9} portlarının hepsi dolu; --port ile başka bir port verin.")

    host = "127.0.0.1" if args.host in ("0.0.0.0", "", "::") else args.host
    adres = f"http://{host}:{sunucu.server_address[1]}"
    print(f"Panel çalışıyor: {adres}")
    llm = islemler.llm_durumu()
    if llm["ulasilabilir"]:
        yuklu = ", ".join(m["ad"] for m in llm["yuklu"]) or "yok"
        print(f"LLM sunucusu: {llm['base_url']} · {len(llm['modeller'])} model · bellekte: {yuklu}")
    else:
        print("LLM sunucusuna ulaşılamadı: LLM'siz kipler çalışır. Modelle denemek için Ollama'yı açın.")
    print("Durdurmak için bu pencerede Ctrl+C.")
    if not args.acma:
        threading.Timer(0.6, webbrowser.open, [adres]).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nPanel kapatıldı.")
    finally:
        sunucu.server_close()


if __name__ == "__main__":
    main()
