"""Etkileşimli panel: tarayıcıda istek yazıp programı görmek, koşullarla oynamak, sonuçlara bakmak.

    python -m planlayici.panel                # http://127.0.0.1:8765 açılır
    python -m planlayici.panel --port 9000    # başka port
    python -m planlayici.panel --acma         # tarayıcıyı kendiliğinden açma
    python -m planlayici.panel --kayittan     # LLM'siz bilgisayarda: kayıttaki model cevaplarıyla
    python -m planlayici.panel --host 0.0.0.0 # aynı ağdaki başka bilgisayarlar da tarayıcıdan açabilsin

LLM'siz kipler (senaryoların altın koşulları, elle kurulan koşullar) model olmadan çalışır. LLM ile
planlamak için Ollama açık olmalı; ayarlar .env'den okunur (bkz. docs/PANEL.md, docs/YEREL_LLM.md).
Ollama'sız bir bilgisayarda --kayittan, senaryoları ve örnek istekleri gemma4:12b'nin kaydedilmiş
cevaplarıyla oynatır (bkz. docs/KURULUM.md).
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path

from planlayici.degerlendirme.calistir import SONUC_KLASORU
from planlayici.panel import islemler
from planlayici.panel.sunucu import PanelSunucusu


def _ag_adresi() -> str | None:
    """Bu bilgisayarın yerel ağdaki adresi. UDP soketi yalnızca yönlendirme için; paket gönderilmez."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.panel", description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765, help="port (doluysa sonraki 9 port denenir)")
    ap.add_argument(
        "--host", default="127.0.0.1",
        help="dinlenecek adres; varsayılan yalnızca bu bilgisayar, 0.0.0.0 aynı ağdakilere de açar (parola yok)",
    )
    ap.add_argument("--acma", action="store_true", help="tarayıcıyı kendiliğinden açma")
    ap.add_argument("--sonuclar", default=str(SONUC_KLASORU), help="deney sonuçlarının klasörü")
    kayit = ap.add_mutually_exclusive_group()
    kayit.add_argument(
        "--kayittan", action="store_true",
        help="LLM'i çağırma, kayıttaki cevapları oynat (veriler/demo_kaydi.json; Ollama gerekmez)",
    )
    kayit.add_argument("--kaydet", action="store_true", help="canlı LLM cevaplarını kayda da yaz")
    args = ap.parse_args(argv)
    if args.kayittan or args.kaydet:
        os.environ["LLM_KAYIT"] = "oynat" if args.kayittan else "kaydet"  # .env'deki ayarı ezer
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
    if args.host == "0.0.0.0" and (ag := _ag_adresi()):
        print(f"Aynı ağdaki başka bilgisayardan: http://{ag}:{sunucu.server_address[1]}")
        print("UYARI: panelde parola yok; ağdaki herkes açabilir. Yalnızca güvendiğiniz ağda kullanın.")
    llm = islemler.llm_durumu()
    k = llm.get("kayit")
    if k and k["kip"] == "oynat" and llm["ulasilabilir"]:
        print(f"Kayıttan oynatma: {k['kayit_sayisi']} cevap ({', '.join(k['modeller'])}); LLM çağrılmıyor.")
        if not k["guncel"]:
            print("UYARI: kayıt eski istemlerle yapılmış; bazı akışlar kayıtta olmayabilir "
                  "(python -m planlayici.llm.kayit --denetle).")
    elif llm["ulasilabilir"]:
        yuklu = ", ".join(m["ad"] for m in llm["yuklu"]) or "yok"
        print(f"LLM sunucusu: {llm['base_url']} · {len(llm['modeller'])} model · bellekte: {yuklu}")
        kisa = [m for m in llm["yuklu"] if m.get("baglam") and m["baglam"] < islemler.ONERILEN_BAGLAM]
        for m in kisa:
            print(f"UYARI: {m['ad']} {m['baglam']} token bağlamla yüklü; uzun istemler kırpılır. "
                  f"OLLAMA_CONTEXT_LENGTH={islemler.ONERILEN_BAGLAM} yapıp Ollama'yı yeniden başlatın.")
        if k:
            print(f"Kayıt açık: canlı cevaplar {k['yol']} dosyasına da yazılıyor.")
    else:
        print(f"LLM kullanılamıyor: {llm['hata'] or 'sunucuya ulaşılamadı'}")
        print("LLM'siz kipler çalışır. Ollama'sız bilgisayarda --kayittan ile kayıttaki cevaplar oynatılabilir.")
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
