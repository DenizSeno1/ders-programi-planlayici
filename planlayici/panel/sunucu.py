"""Panelin HTTP sunucusu: yalnızca standart kütüphane, varsayılan olarak yalnızca bu bilgisayardan erişilir.

Arayüz dosyaları `arayuz/` klasöründe; veri JSON uç noktalarından gelir:

    GET  /api/durum            LLM sunucusu, modeller, bölümler, sonuç klasörü
    GET  /api/bolum/<no>       bölüm verisi
    GET  /api/senaryolar       S1–S8 ve ES1–ES6
    GET  /api/sonuclar?etiket= deney sonuçlarının özeti
    GET  /api/is/<id>          arka plan işinin durumu
    POST /api/coz              koşullarla LLM'siz çöz
    POST /api/kosul            elle eklenen koşulu doğrula
    POST /api/planla           LLM ile planla (arka plan işi)
    POST /api/uzlas            çelişkiyi LLM'e açıklat (arka plan işi)
    POST /api/llm/isit         modeli belleğe yükle (arka plan işi)
    POST /api/llm/bosalt       modeli bellekten çıkar
    POST /api/sayfa            durumu tek sayfalık HTML olarak indir
"""

from __future__ import annotations

import json
import sys
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from planlayici.panel import islemler

ARAYUZ = Path(__file__).resolve().parent / "arayuz"
STATIK = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/panel.css": ("panel.css", "text/css; charset=utf-8"),
    "/panel.js": ("panel.js", "text/javascript; charset=utf-8"),
}
YEREL_ADLAR = {"127.0.0.1", "localhost", "::1"}
EN_BUYUK_GOVDE = 2_000_000


class PanelSunucusu(ThreadingHTTPServer):
    daemon_threads = True
    # Windows'ta SO_REUSEADDR aynı portu ikinci bir sürecin de açmasına izin verir; dolu portu fark edelim
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, adres: tuple[str, int], sonuc_klasoru: Path):
        super().__init__(adres, Isleyici)
        self.sonuc_klasoru = Path(sonuc_klasoru)
        self.isler = islemler.IsYoneticisi()
        # Yalnızca yerel adreste dinleniyorsa başka adla gelen istekler reddedilir (DNS rebinding'e karşı)
        self.yalniz_yerel = adres[0] in YEREL_ADLAR

    def handle_error(self, request, client_address) -> None:
        # Tarayıcı cevabı beklemeden bağlantıyı kapattı (sayfa yenilendi, sekme kapandı): hata değil
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class Isleyici(BaseHTTPRequestHandler):
    server: PanelSunucusu
    server_version = "PlanlayiciPanel/1.0"

    # --- yardımcılar ---

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - üst sınıfın imzası
        pass  # her istek için satır basma; hatalar _hata_yaz ile yazılır

    def _hata_yaz(self, mesaj: str) -> None:
        sys.stderr.write(f"[panel] {self.command} {self.path}: {mesaj}\n")

    def _host_uygun(self) -> bool:
        if not self.server.yalniz_yerel:
            return True
        host = (self.headers.get("Host") or "").strip().lower()
        if host.startswith("["):
            ad = host[1 : host.find("]")] if "]" in host else host
        else:
            ad = host.rsplit(":", 1)[0]
        return ad in YEREL_ADLAR

    def _gonder(self, kod: int, govde: bytes, tur: str, ek_basliklar: dict | None = None) -> None:
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for ad, deger in (ek_basliklar or {}).items():
            self.send_header(ad, deger)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(govde)

    def _json(self, kod: int, veri) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self._gonder(kod, govde, "application/json; charset=utf-8")

    def _hata(self, kod: int, mesaj: str) -> None:
        self._json(kod, {"hata": mesaj})

    def _dosya(self, ad: str, tur: str) -> None:
        try:
            govde = (ARAYUZ / ad).read_bytes()
        except OSError:
            return self._hata(HTTPStatus.NOT_FOUND, f"{ad} bulunamadı")
        self._gonder(HTTPStatus.OK, govde, tur)

    def _govdeyi_oku(self) -> bytes | None:
        """İsteğin gövdesi; uzunluğu geçersizse None."""
        try:
            uzunluk = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        return self.rfile.read(uzunluk) if 0 <= uzunluk <= EN_BUYUK_GOVDE else None

    def _govde(self) -> dict:
        tur = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if tur != "application/json":
            raise islemler.PanelHatasi("İstek gövdesi JSON olmalı (Content-Type: application/json).")
        if self._ham_govde is None:
            raise islemler.PanelHatasi("İstek gövdesinin uzunluğu geçersiz.")
        try:
            veri = json.loads(self._ham_govde.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise islemler.PanelHatasi(f"JSON okunamadı: {e}") from e
        if not isinstance(veri, dict):
            raise islemler.PanelHatasi("İstek gövdesi bir JSON nesnesi olmalı.")
        return veri

    def _guvenli(self, islem) -> None:
        """İşlemi çalıştırır; hataları uygun HTTP koduyla JSON olarak döndürür."""
        if not self._host_uygun():
            return self._hata(HTTPStatus.FORBIDDEN, "Panel yalnızca bu bilgisayardan açılabilir.")
        try:
            islem()
        except islemler.Mesgul as e:
            self._hata(HTTPStatus.CONFLICT, str(e))
        except (islemler.PanelHatasi, KeyError, TypeError, ValueError) as e:
            mesaj = str(e) if isinstance(e, islemler.PanelHatasi) else f"Geçersiz istek: {type(e).__name__}: {e}"
            self._hata(HTTPStatus.BAD_REQUEST, mesaj)
        except ConnectionError:
            raise  # PanelSunucusu.handle_error sessizce geçer
        except Exception as e:  # beklenmeyen hata: ayrıntı sunucu penceresine
            self._hata_yaz(traceback.format_exc())
            self._hata(HTTPStatus.INTERNAL_SERVER_ERROR, f"Sunucu hatası: {type(e).__name__}: {e}")

    @staticmethod
    def _bolum_no(deger) -> int:
        try:
            return int(deger)
        except (TypeError, ValueError):
            raise islemler.PanelHatasi(f"Geçersiz bölüm: {deger!r}") from None

    def _is_baslat(self, tur: str, hedef) -> None:
        is_ = self.server.isler.baslat(tur, hedef)
        self._json(HTTPStatus.ACCEPTED, {"is": is_.id})

    # --- GET ---

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        self._guvenli(self._get)

    def _get(self) -> None:
        url = urlparse(self.path)
        yol, sorgu = url.path, parse_qs(url.query)
        if yol in STATIK:
            return self._dosya(*STATIK[yol])
        if yol == "/api/durum":
            return self._json(
                HTTPStatus.OK,
                {
                    "llm": islemler.llm_durumu(),
                    "llm_isi_suruyor": self.server.isler.calisiyor_mu(),
                    "bolumler": [
                        {"no": no, "ad": islemler.bolum_yukle(no).ad, "kisa_ad": ayar["kisa_ad"]}
                        for no, ayar in islemler.BOLUMLER.items()
                    ],
                    "sonuc_klasoru": str(self.server.sonuc_klasoru),
                    "ornek_istekler": {str(no): list(i) for no, i in islemler.ORNEK_ISTEKLER.items()},
                },
            )
        if yol == "/api/llm":
            return self._json(HTTPStatus.OK, islemler.llm_durumu())
        if yol.startswith("/api/bolum/"):
            return self._json(HTTPStatus.OK, islemler.bolum_sozlugu(self._bolum_no(yol.rsplit("/", 1)[1])))
        if yol == "/api/senaryolar":
            return self._json(HTTPStatus.OK, islemler.senaryolar())
        if yol == "/api/sonuclar":
            etiket = (sorgu.get("etiket") or ["faz3,faz4"])[0].strip() or None
            return self._json(HTTPStatus.OK, islemler.sonuc_ozeti(self.server.sonuc_klasoru, etiket))
        if yol.startswith("/api/is/"):
            is_ = self.server.isler.getir(yol.rsplit("/", 1)[1])
            if is_ is None:
                return self._hata(HTTPStatus.NOT_FOUND, "İş bulunamadı (sunucu yeniden başlamış olabilir).")
            return self._json(HTTPStatus.OK, is_.sozluk())
        return self._hata(HTTPStatus.NOT_FOUND, f"Bulunamadı: {yol}")

    # --- POST ---

    def do_POST(self) -> None:
        # İstek reddedilecek olsa da gövde önce okunur: okunmadan kapanan bağlantı, hata cevabı ulaşmadan kopabiliyor
        self._ham_govde = self._govdeyi_oku()
        self._guvenli(self._post)

    def _post(self) -> None:
        yol = urlparse(self.path).path
        veri = self._govde()
        if yol == "/api/coz":
            return self._json(
                HTTPStatus.OK,
                islemler.coz_yukle(
                    self._bolum_no(veri.get("bolum")), veri.get("kosullar", []), bool(veri.get("kalite", True))
                ),
            )
        if yol == "/api/kosul":
            return self._json(
                HTTPStatus.OK, islemler.kosul_dogrula(self._bolum_no(veri.get("bolum")), veri.get("kosul") or {})
            )
        if yol == "/api/planla":
            istekler = [str(s).strip() for s in veri.get("istekler") or [] if str(s).strip()]
            if not istekler:
                raise islemler.PanelHatasi("En az bir istek yazın.")
            if len(istekler) > 20:
                raise islemler.PanelHatasi("En çok 20 istek verilebilir.")
            bolum_no = self._bolum_no(veri.get("bolum"))
            islemler.bolum_yukle(bolum_no)
            return self._is_baslat(
                "planla",
                lambda is_: islemler.planla_isi(
                    is_,
                    bolum_no,
                    istekler,
                    veri.get("model"),
                    llm_kontrol=bool(veri.get("llm_kontrol", True)),
                    kalite=bool(veri.get("kalite", True)),
                    kiyas=bool(veri.get("kiyas", False)),
                ),
            )
        if yol == "/api/uzlas":
            bolum_no = self._bolum_no(veri.get("bolum"))
            kosullar = veri.get("kosullar") or []
            return self._is_baslat(
                "uzlas", lambda is_: islemler.uzlas_isi(is_, bolum_no, kosullar, veri.get("model"))
            )
        if yol == "/api/llm/isit":
            return self._is_baslat("isit", lambda is_: islemler.isit_isi(is_, veri.get("model")))
        if yol == "/api/llm/bosalt":
            return self._json(HTTPStatus.OK, islemler.model_bosalt(str(veri.get("model") or "")))
        if yol == "/api/sayfa":
            html = islemler.sayfa_html(veri).encode("utf-8")
            return self._gonder(
                HTTPStatus.OK,
                html,
                "text/html; charset=utf-8",
                {"Content-Disposition": 'attachment; filename="ders_programi.html"'},
            )
        return self._hata(HTTPStatus.NOT_FOUND, f"Bulunamadı: {yol}")
