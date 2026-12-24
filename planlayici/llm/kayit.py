"""Panel demosu için LLM cevaplarını kaydetme ve kayıttan oynatma.

Kayıttan oynatmada LLM hiç çağrılmaz: gerçek modelle (gemma4:12b) önceden kaydedilmiş cevaplar
döner, çözücü ve doğrulama adımları her seferinde yeniden çalışır. Böylece panel demosu ekran kartı
ya da Ollama olmayan bir bilgisayarda (ör. sunum bilgisayarı) aynı sonuçlarla yürür.

- Anahtar isteğin tamamıdır: model + mesajlar + JSON şeması. İstem, bölüm verisi ya da istek
  metninde bir harf değişse anahtar da değişir; kayıtta olmayan istek açık bir hatayla durur,
  uydurma cevap üretilmez.
- Yalnızca panel kullanır. Deney komutları (`python -m planlayici.degerlendirme ...`) kaydı hiç
  okumaz; ölçümler her zaman canlı modelle yapılır.

Ayar (.env ya da ortam değişkeni):

    LLM_KAYIT=oynat          # kayıttan oynat: LLM sunucusu gerekmez
    LLM_KAYIT=kaydet         # canlı LLM'i çağır, cevapları kayda da yaz
    LLM_KAYIT_DOSYASI=...    # varsayılan veriler/demo_kaydi.json

Komutlar:

    python -m planlayici.panel --kayittan          # paneli kayıttan oynatmayla aç
    python -m planlayici.llm.kayit                 # kaydın özeti
    python -m planlayici.llm.kayit --denetle       # bütün demo akışlarını kayıttan oynatıp dene
    python -m planlayici.llm.kayit --kaydet        # demo akışlarını canlı modelle kaydet
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from planlayici.llm.istemci import LLMBaglantiHatasi, LLMIstemci

KOK = Path(__file__).resolve().parents[2]
VARSAYILAN_DOSYA = KOK / "veriler" / "demo_kaydi.json"
ISTEM_DOSYASI = KOK / "planlayici" / "ajanlar" / "istemler.py"
KAYIT_SURUMU = 1
KIPLER = ("", "kaydet", "oynat")


class KayitHatasi(LLMBaglantiHatasi):
    """Kayıt dosyası yok ya da bozuk, ya da istenen cevap kayıtta değil."""


def istem_surumu() -> str:
    """istemler.py'nin kısa özeti (deney sonuçlarındaki `istem_surumu` ile aynı hesap)."""
    return hashlib.sha256(ISTEM_DOSYASI.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:10]


def kayit_ayari() -> tuple[str, Path]:
    """Ortamdan kip ve kayıt dosyası. Kip doğrulanmaz (bkz. KIPLER); göreli yol repo köküne göredir."""
    kip = os.environ.get("LLM_KAYIT", "").strip().lower()
    dosya = os.environ.get("LLM_KAYIT_DOSYASI", "").strip()
    yol = Path(dosya) if dosya else VARSAYILAN_DOSYA
    return kip, (yol if yol.is_absolute() else KOK / yol)


def anahtar(model: str, mesajlar: list[dict], json_semasi: dict | None) -> str:
    govde = json.dumps(
        {"model": model, "mesajlar": mesajlar, "sema": json_semasi},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(govde.encode("utf-8")).hexdigest()


def _ozet(mesajlar: list[dict]) -> str:
    """Kayıtta okunabilir bir iz: son kullanıcı mesajının son dolu satırı."""
    for m in reversed(mesajlar):
        if m.get("role") == "user" and isinstance(m.get("content"), str):
            satirlar = [s.strip() for s in m["content"].splitlines() if s.strip()]
            return satirlar[-1][:160] if satirlar else ""
    return ""


class KayitDosyasi:
    """`{"surum", "istem_surumu", "olusturma", "guncelleme", "kayitlar": {anahtar: kayıt}}`."""

    def __init__(self, yol: Path, veri: dict | None = None):
        self.yol = Path(yol)
        self.veri = veri or {
            "surum": KAYIT_SURUMU, "istem_surumu": None, "olusturma": None, "guncelleme": None, "kayitlar": {},
        }

    @classmethod
    def ac(cls, yol: Path, olustur: bool = False) -> KayitDosyasi:
        yol = Path(yol)
        if not yol.exists():
            if olustur:
                return cls(yol)
            raise KayitHatasi(
                f"Kayıt dosyası bulunamadı: {yol}. Repoda veriler/demo_kaydi.json olarak gelir; "
                "yeniden kaydetmek için: python -m planlayici.llm.kayit --kaydet"
            )
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise KayitHatasi(f"Kayıt dosyası okunamadı ({yol}): {e}") from e
        if not isinstance(veri, dict) or veri.get("surum") != KAYIT_SURUMU or not isinstance(veri.get("kayitlar"), dict):
            raise KayitHatasi(f"Kayıt dosyasının biçimi tanınmadı ({yol}); yeniden kaydedin.")
        return cls(yol, veri)

    @property
    def kayitlar(self) -> dict:
        return self.veri["kayitlar"]

    @property
    def modeller(self) -> list[str]:
        return sorted({k["model"] for k in self.kayitlar.values() if k.get("model")})

    def getir(self, a: str) -> dict | None:
        return self.kayitlar.get(a)

    def ekle(self, a: str, kayit: dict) -> None:
        simdi = datetime.now().isoformat(timespec="seconds")
        self.kayitlar[a] = kayit
        self.veri["istem_surumu"] = kayit.get("istem")
        self.veri["olusturma"] = self.veri.get("olusturma") or simdi
        self.veri["guncelleme"] = simdi
        self.yaz()

    def yaz(self) -> None:
        """Önce geçici dosyaya yazar, sonra yerine koyar: yarıda kesilse de kayıt bozulmaz."""
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        gecici = self.yol.with_name(self.yol.name + ".yaziliyor")
        # Her sistemde LF: repodaki kayıt Windows'ta yeniden yazılınca satır sonları yüzünden değişmesin
        gecici.write_text(json.dumps(self.veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        os.replace(gecici, self.yol)

    def ozet(self) -> dict:
        try:
            guncel = istem_surumu()
        except OSError:
            guncel = None
        surumler = sorted({k.get("istem") or "?" for k in self.kayitlar.values()})
        return {
            "dosya": self.yol.name,
            "yol": str(self.yol),
            "kayit_sayisi": len(self.kayitlar),
            "modeller": self.modeller,
            "istem_surumleri": surumler,
            "guncel_istem_surumu": guncel,
            "guncel": bool(self.kayitlar) and surumler == [guncel],
            "guncelleme": self.veri.get("guncelleme"),
        }


class KaydedenIstemci(LLMIstemci):
    """Canlı istemciyi sarar, her cevabı kayda yazar. Kayıtta olan istek LLM'e yeniden gitmez."""

    def __init__(self, ic: LLMIstemci, kayit: KayitDosyasi):
        self.ic = ic
        self.kayit = kayit
        self.model = getattr(ic, "model", None) or "?"
        self.cagri_sayisi = 0
        self.kayittan = 0  # kayıtta bulunduğu için LLM'e gitmeyen çağrılar

    # Token sayaçları canlı istemcinin: kayıttan dönen cevaplar token harcamaz
    prompt_token = property(lambda self: self.ic.prompt_token)
    cevap_token = property(lambda self: self.ic.cevap_token)
    kesilen_cevap = property(lambda self: self.ic.kesilen_cevap)
    son_kullanim = property(lambda self: getattr(self.ic, "son_kullanim", None))

    def bilgi(self) -> dict:
        return {**self.ic.bilgi(), "kayit": "kaydet", "kayit_dosyasi": self.kayit.yol.name}

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        self.cagri_sayisi += 1
        a = anahtar(self.model, mesajlar, json_semasi)
        onceki = self.kayit.getir(a)
        if onceki is not None:
            self.kayittan += 1
            return onceki["cevap"]
        t = time.perf_counter()
        cevap = self.ic.sohbet(mesajlar, json_semasi)
        self.kayit.ekle(a, {
            "model": self.model,
            "istem": istem_surumu(),
            "ozet": _ozet(mesajlar),
            "sure_sn": round(time.perf_counter() - t, 2),
            "cevap": cevap,
        })
        return cevap


class OynatanIstemci(LLMIstemci):
    """LLM'i çağırmaz, kayıttaki cevabı döndürür. Kayıtta olmayan istek KayitHatasi verir."""

    oynatma = True

    def __init__(self, kayit: KayitDosyasi, model: str):
        self.kayit = kayit
        self.model = model
        self.cagri_sayisi = 0
        self.son_kayit_suresi: float | None = None  # son cevap kaydedilirken kaç sn sürmüştü
        self.kullanilan: set[str] = set()  # denetim için: hangi kayıtlar kullanıldı
        self.eksik: list[str] = []  # kayıtta bulunamayan isteklerin özeti

    def bilgi(self) -> dict:
        return {
            "saglayici": "kayit",
            "kayit": "oynat",
            "model": self.model,
            "kayit_dosyasi": self.kayit.yol.name,
            "istem_surumu": self.kayit.veri.get("istem_surumu"),
        }

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        a = anahtar(self.model, mesajlar, json_semasi)
        kayit = self.kayit.getir(a)
        if kayit is None:
            istek = _ozet(mesajlar)
            self.eksik.append(istek)
            raise KayitHatasi(
                f"Bu istek kayıtta yok (kayıttan oynatma, {self.model}): '{istek[:80]}'. Kayıtta S1–S8 ve "
                "ES1–ES6 senaryoları ile örnek istekler var. Yeni bir istek için canlı model gerekir: paneli "
                "--kayittan olmadan açın (.env'de LLM_KAYIT=oynat satırı varsa silin)."
            )
        self.cagri_sayisi += 1
        self.son_kayit_suresi = kayit.get("sure_sn")
        self.kullanilan.add(a)
        return kayit["cevap"]


def oynatan_kur(model: str | None, dosya: Path) -> OynatanIstemci:
    """Kayıttan oynatan istemci. Model verilmezse kayıttaki tek model seçilir."""
    kayit = KayitDosyasi.ac(dosya)
    modeller = kayit.modeller
    model = (model or "").strip()
    if not model:
        if len(modeller) != 1:
            raise KayitHatasi(f"Kayıtta {len(modeller)} model var ({', '.join(modeller) or '-'}); birini seçin.")
        model = modeller[0]
    elif model not in modeller:
        raise KayitHatasi(f"'{model}' modelinin kaydı yok. Kayıttaki modeller: {', '.join(modeller) or 'yok'}.")
    return OynatanIstemci(kayit, model)


# --- Demo akışları: kaydetmek ve kayıttan denemek ------------------------------------------------


def demo_akislari() -> list[dict]:
    """Panel demosunun LLM'e giden bütün çağrılarını üreten akışlar.

    Yorumlama her isteği ayrı ayrı çevirir; bu yüzden bir senaryonun istekleri kaydedilince onların
    herhangi bir alt kümesi ya da sırası da kayıtta olur. Öz-kontrol açık ve kapalı ayrı akışlardır
    (doğrulayıcının sorusu yalnızca açıkken gider). LLM kıyası ve uzlaştırıcı ise isteklerin ya da
    koşulların tamamını tek istemde gönderir; onlar senaryonun kendi listesiyle kaydedilir. Panelde
    örnek istekler tıklama sırasıyla eklendiği için kıyas, örnek isteklerin her alt kümesi ve sırası
    için ayrıca kaydedilir (yorumlamaları zaten kayıtta; yeni olan yalnızca kıyasın sorusu).
    """
    from itertools import permutations

    from planlayici.panel import islemler

    akislar: list[dict] = []
    for s in islemler.senaryolar():
        akislar.append({"ad": f"{s['id']} · öz-kontrol açık · kıyas", "tur": "planla", "bolum": s["bolum"],
                        "istekler": s["istekler"], "llm_kontrol": True, "kiyas": True})
        akislar.append({"ad": f"{s['id']} · öz-kontrol kapalı", "tur": "planla", "bolum": s["bolum"],
                        "istekler": s["istekler"], "llm_kontrol": False, "kiyas": False})
        if not s["cozulebilir"]:
            akislar.append({"ad": f"{s['id']} · altın koşullarda uzlaştırıcı", "tur": "uzlas",
                            "bolum": s["bolum"], "kosullar": s["beklenen_kosullar"]})
    for bolum, istekler in islemler.ORNEK_ISTEKLER.items():
        if istekler:
            akislar.append({"ad": f"bölüm {bolum} örnek istekleri · öz-kontrol açık · kıyas", "tur": "planla",
                            "bolum": bolum, "istekler": list(istekler), "llm_kontrol": True, "kiyas": True})
            akislar.append({"ad": f"bölüm {bolum} örnek istekleri · öz-kontrol kapalı", "tur": "planla",
                            "bolum": bolum, "istekler": list(istekler), "llm_kontrol": False, "kiyas": False})
            for n in range(1, len(istekler) + 1):
                for sira in permutations(range(len(istekler)), n):
                    if sira == tuple(range(len(istekler))):
                        continue  # bütün istekler kendi sırasıyla: yukarıda
                    akislar.append({"ad": f"bölüm {bolum} örnek istekleri {'+'.join(str(i + 1) for i in sira)} · kıyas",
                                    "tur": "planla", "bolum": bolum, "istekler": [istekler[i] for i in sira],
                                    "llm_kontrol": False, "kiyas": True})
    return akislar


def _akisi_calistir(akis: dict, istemci: LLMIstemci) -> None:
    from planlayici.panel import islemler

    is_ = islemler.Is(akis["tur"])
    if akis["tur"] == "planla":
        islemler.planla_isi(is_, akis["bolum"], akis["istekler"], istemci.model, llm_kontrol=akis["llm_kontrol"],
                            kalite=False, kiyas=akis["kiyas"], istemci=istemci)
    else:
        islemler.uzlas_isi(is_, akis["bolum"], akis["kosullar"], istemci.model, istemci=istemci)


def demo_kaydet(ic: LLMIstemci, dosya: Path, sinir: int | None = None, yazdir=print) -> dict:
    """Akışları canlı istemciyle koşar, cevapları kayda yazar. Kayıtta olanlar yeniden sorulmaz."""
    kayit = KayitDosyasi.ac(dosya, olustur=True)
    akislar = demo_akislari()[:sinir] if sinir else demo_akislari()
    baslangic = time.monotonic()
    hatalar = []
    for i, akis in enumerate(akislar, 1):
        t = time.monotonic()
        istemci = KaydedenIstemci(ic, kayit)
        try:
            _akisi_calistir(akis, istemci)
        except Exception as e:  # bir akış düşse de ötekiler kaydedilsin
            hatalar.append(f"{akis['ad']}: {e}")
            yazdir(f"[{i}/{len(akislar)}] {akis['ad']}: HATA {e}")
            continue
        yeni = istemci.cagri_sayisi - istemci.kayittan
        yazdir(f"[{i}/{len(akislar)}] {akis['ad']}: {yeni} yeni cevap, {time.monotonic() - t:.0f} sn")
    return {**kayit.ozet(), "akis": len(akislar), "hata": hatalar, "sure_sn": round(time.monotonic() - baslangic)}


def demo_denetle(dosya: Path, model: str | None = None, yazdir=print) -> dict:
    """Bütün demo akışlarını kayıttan oynatır (LLM çağrılmaz) ve kayıtta eksik çağrıları sayar."""
    kayit = KayitDosyasi.ac(dosya)
    model = oynatan_kur(model, dosya).model
    akislar = demo_akislari()
    eksikler: list[str] = []
    kullanilan: set[str] = set()
    for i, akis in enumerate(akislar, 1):
        istemci = OynatanIstemci(kayit, model)
        hata = None
        try:
            _akisi_calistir(akis, istemci)
        except KayitHatasi:
            pass  # eksik çağrı istemci.eksik'te
        except Exception as e:
            hata = f"{type(e).__name__}: {e}"
        kullanilan |= istemci.kullanilan
        sorun = hata or (f"{len(istemci.eksik)} çağrı kayıtta yok ('{istemci.eksik[0][:60]}')" if istemci.eksik else None)
        if sorun:
            eksikler.append(f"{akis['ad']}: {sorun}")
        yazdir(f"[{i}/{len(akislar)}] {akis['ad']}: " + ("EKSİK" if sorun else f"tam ({istemci.cagri_sayisi} cevap)"))
    return {
        **kayit.ozet(),
        "model": model,
        "akis": len(akislar),
        "tam_akis": len(akislar) - len(eksikler),
        "eksikler": eksikler,
        "kullanilmayan": len(set(kayit.kayitlar) - kullanilan),
    }


def main(argv: list[str] | None = None) -> None:
    import argparse

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="python -m planlayici.llm.kayit", description=__doc__.splitlines()[0])
    is_ = ap.add_mutually_exclusive_group()
    is_.add_argument("--kaydet", action="store_true", help="demo akışlarını canlı modelle koşup kaydet")
    is_.add_argument("--denetle", action="store_true", help="bütün demo akışlarını kayıttan oynatıp dene")
    ap.add_argument("--model", default=None, help="model (kaydederken varsayılan .env'deki LLM_MODEL)")
    ap.add_argument("--dosya", default=None, help=f"kayıt dosyası (varsayılan {VARSAYILAN_DOSYA.relative_to(KOK)})")
    ap.add_argument("--sifirdan", action="store_true", help="kaydederken eski kaydı silip baştan başla")
    ap.add_argument("--sinir", type=int, default=None, help="kaydederken yalnızca ilk N akış (hızlı deneme)")
    args = ap.parse_args(argv)

    if args.kaydet:
        from planlayici.panel import islemler

        a = islemler.llm_ayarlari()  # .env'i de yükler
        dosya = Path(args.dosya).resolve() if args.dosya else kayit_ayari()[1]
        model = args.model or a["model"] or islemler.ONERILEN_MODEL
        if args.sifirdan and dosya.exists():
            dosya.unlink()
        print(f"Kaydediliyor: {model} → {dosya}")
        ozet = demo_kaydet(islemler.canli_istemci(model), dosya, args.sinir)
        print(f"\n{ozet['akis']} akış, {ozet['sure_sn']} sn; kayıtta {ozet['kayit_sayisi']} cevap.")
        if ozet["hata"]:
            print(f"{len(ozet['hata'])} akış hata verdi (LLM açık mı?):")
            for h in ozet["hata"]:
                print(f"  - {h}")
            raise SystemExit(1)
        print("Kayıttan oynatmayı denemek için: python -m planlayici.llm.kayit --denetle")
        return

    dosya = Path(args.dosya).resolve() if args.dosya else kayit_ayari()[1]
    try:
        if args.denetle:
            print(f"Kayıttan deneniyor (LLM çağrılmaz): {dosya}")
            d = demo_denetle(dosya, args.model)
            print(f"\n{d['tam_akis']}/{d['akis']} akış kayıttan eksiksiz oynadı ({d['model']}).")
            for e in d["eksikler"]:
                print(f"  - {e}")
            if d["kullanilmayan"]:
                print(f"{d['kullanilmayan']} kayıt hiçbir akışta kullanılmadı (eski istemlerden kalmış olabilir; "
                      "temizlemek için --kaydet --sifirdan).")
            if d["eksikler"]:
                print("Kayıt güncel değil. Canlı modelle yeniden kaydedin: python -m planlayici.llm.kayit --kaydet")
                raise SystemExit(1)
            return
        o = KayitDosyasi.ac(dosya).ozet()
    except KayitHatasi as e:
        print(f"HATA: {e}")
        raise SystemExit(1) from None
    print(f"Kayıt: {o['yol']}")
    print(f"{o['kayit_sayisi']} cevap · model: {', '.join(o['modeller']) or '-'} · son güncelleme: {o['guncelleme']}")
    durum = "güncel" if o["guncel"] else f"ESKİ (şimdiki istem sürümü {o['guncel_istem_surumu']}; yeniden kaydedin)"
    print(f"İstem sürümü: {', '.join(o['istem_surumleri'])} → {durum}")


if __name__ == "__main__":
    main()
