"""Uzlaştırıcı ajan: çelişen koşullar -> Türkçe açıklama + uzlaşma önerileri.

Her öneri, metninin yanında koşul listesinde yapılacak tek bir değişiklik olarak da yazılır:
çelişen koşullardan birini değiştirmek (`degistir`), tercihe çevirmek (`tercihe_cevir`) ya da
kapatmak (`kapat`). Böylece öneri çözücüyle denenebilir (bkz. planlayici/oneri_denetimi.py) ve
kullanıcıya yalnızca programı gerçekten kurduran öneriler doğrulanmış olarak gösterilir.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from planlayici.ajanlar import istemler
from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.alan import Bolum
from planlayici.kosullar import Kosul, kanonik, referans_hatalari
from planlayici.llm.istemci import LLMIstemci

EYLEMLER = ("degistir", "tercihe_cevir", "kapat")

# Değişiklikte aynı kalması gereken alanlar: öneri koşulu başka bir hocaya, derse ya da gruba
# kaydıramaz ("Ahmet Hoca yerine Mehmet Hoca cuma gelmesin" bir uzlaşma değildir).
_KIMLIK_ALANLARI = ("tip", "hedef_turu", "hedef_id", "ders_id")


class _YapisalOneri(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)

    metin: str
    kosul_no: int
    eylem: Literal["degistir", "tercihe_cevir", "kapat"]
    yeni_kosul: Kosul | None = None


class _YapisalCevap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    aciklama: str
    oneriler: list[_YapisalOneri]


_YAPISAL_SEMA = _YapisalCevap.model_json_schema(mode="serialization")

# Çelişen koşul bulunamadıysa (temel kurallar tek başına çözümsüz) sorun bölüm verisindedir;
# öneriler koşul değişikliği olamaz, yalnızca metindir.
_METIN_SEMASI = {
    "type": "object",
    "properties": {
        "aciklama": {"type": "string"},
        "oneriler": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["aciklama", "oneriler"],
    "additionalProperties": False,
}

_KOSUL = TypeAdapter(Kosul)


@dataclass
class OneriDegisikligi:
    """Uzlaştırıcının bir önerisi: metni ve koşul listesinde yapılacak değişiklik.

    durum:
      denenmedi     değişiklik okundu, çözücüye henüz verilmedi
      cozuyor       değişiklik uygulanınca program kuruluyor (çözücü doğruladı)
      cozmuyor      değişiklik uygulanınca da çözüm yok
      belirsiz      çözücü süre sınırında karar veremedi
      gecersiz      değişiklik okunamadı ya da kurala uymuyor (neden'de yazar)
      denetlenemez  öneri yalnızca metin; çözücüyle denenecek bir değişiklik yok
    """

    metin: str
    eylem: str = ""
    kosul: int | None = None  # koşul listesindeki sıra (çelişen kümedeki numara değil)
    yeni_kosul: Kosul | None = None  # yalnızca "degistir"
    durum: str = "denenmedi"
    neden: str = ""
    ham: dict | None = None  # geçersiz önerinin LLM'den geldiği hali (neden geçersiz sayıldığı incelenebilsin)

    def sozluk(self) -> dict:
        s = {
            "metin": self.metin,
            "eylem": self.eylem,
            "kosul": self.kosul,
            "yeni_kosul": self.yeni_kosul.model_dump() if self.yeni_kosul is not None else None,
            "durum": self.durum,
            "neden": self.neden,
        }
        if self.ham is not None:
            s["ham"] = self.ham
        return s


@dataclass
class UzlasmaOnerisi:
    aciklama: str
    oneriler: list[str] = field(default_factory=list)  # önerilerin metinleri, sırayla
    degisiklikler: list[OneriDegisikligi] = field(default_factory=list)  # LLM'siz yedekte boş


def _ilk_hata(e: ValidationError) -> str:
    h = e.errors()[0]
    yer = ".".join(str(x) for x in h["loc"])
    mesaj = str(h["msg"]).removeprefix("Value error, ")
    return f"{yer}: {mesaj}" if yer else mesaj


def _varsayilan_metin(eylem: str, eski: Kosul) -> str:
    ad = f"'{eski.kaynak_metin or eski.tip}'"
    if eylem == "kapat":
        return f"{ad} koşulu kaldırılabilir."
    if eylem == "tercihe_cevir":
        return f"{ad} koşulu tercihe çevrilebilir."
    return f"{ad} koşulu gevşetilebilir."


def degisiklik_oku(
    ham, celisen_indeksler: list[int], kosullar: list[Kosul], bolum: Bolum
) -> OneriDegisikligi | None:
    """LLM'in yazdığı tek öneriyi okur. Boş öneri None; kurala uymayan öneri "gecersiz" döner
    (LLM'in yazdığı hali `ham` alanında saklanır)."""
    d = _degisiklik_oku(ham, celisen_indeksler, kosullar, bolum)
    if d is not None and d.durum == "gecersiz" and isinstance(ham, dict):
        d.ham = ham
    return d


def _degisiklik_oku(
    ham, celisen_indeksler: list[int], kosullar: list[Kosul], bolum: Bolum
) -> OneriDegisikligi | None:
    if isinstance(ham, str):
        metin = ham.strip()
        if not metin:
            return None
        return OneriDegisikligi(
            metin, durum="denetlenemez", neden="Öneri koşul değişikliği olarak yazılmamış."
        )
    if not isinstance(ham, dict):
        return None
    metin = str(ham.get("metin") or "").strip()
    eylem = str(ham.get("eylem") or "").strip()
    d = OneriDegisikligi(metin, eylem=eylem)
    if eylem not in EYLEMLER:
        d.durum, d.neden = "gecersiz", f"Bilinmeyen eylem: {eylem!r}"
        return d if metin else None
    try:
        no = int(ham.get("kosul_no"))
    except (TypeError, ValueError):
        no = 0
    if not 1 <= no <= len(celisen_indeksler):
        d.durum = "gecersiz"
        d.neden = f"Koşul numarası çelişen koşullar arasında yok: {ham.get('kosul_no')!r}"
        return d if metin else None
    d.kosul = celisen_indeksler[no - 1]
    eski = kosullar[d.kosul]
    if not d.metin:
        d.metin = _varsayilan_metin(eylem, eski)
    if eylem != "degistir":
        return d

    if ham.get("yeni_kosul") is None:
        d.durum, d.neden = "gecersiz", "Değiştirme önerisinde yeni koşul yazılmamış."
        return d
    try:
        yeni = _KOSUL.validate_python(ham["yeni_kosul"])
    except ValidationError as e:
        d.durum, d.neden = "gecersiz", "Yeni koşul şemaya uymuyor: " + _ilk_hata(e)
        return d
    farkli = [a for a in _KIMLIK_ALANLARI if getattr(yeni, a, None) != getattr(eski, a, None)]
    if farkli:
        d.durum = "gecersiz"
        d.neden = "Öneri koşulun kendisini ya da hedefini değiştiriyor (" + ", ".join(farkli) + ")."
        return d
    if yeni.zorunlu != eski.zorunlu:
        # Tercihe çevirmenin kendi eylemi var; değiştirme koşulu zorunlu bırakarak gevşetir.
        d.durum = "gecersiz"
        d.neden = "Değiştirme önerisi koşulu tercihe çeviriyor; bunun için tercihe_cevir eylemi var."
        return d
    hatalar = referans_hatalari(yeni, bolum)
    if hatalar:
        d.durum, d.neden = "gecersiz", "Yeni koşul bölüm verisine uymuyor: " + "; ".join(hatalar)
        return d
    # Kaynak metin kullanıcının söylediği ifadedir; uzlaşmayla değişmez.
    yeni = yeni.model_copy(update={"kaynak_metin": eski.kaynak_metin})
    if kanonik(yeni) == kanonik(eski):
        d.durum, d.neden = "gecersiz", "Yeni koşul eskisiyle aynı; değişiklik yok."
        return d
    d.yeni_kosul = yeni
    return d


def _ayni_degisiklik(a: OneriDegisikligi, b: OneriDegisikligi) -> bool:
    """İki öneri koşul listesinde aynı değişikliği mi yapıyor? (Geçersizler karşılaştırılmaz.)"""
    if a.kosul is None or a.durum == "gecersiz" or b.durum == "gecersiz":
        return False
    if (a.eylem, a.kosul) != (b.eylem, b.kosul):
        return False
    if a.eylem != "degistir":
        return True
    return kanonik(a.yeni_kosul) == kanonik(b.yeni_kosul)


class Uzlastirici:
    def __init__(self, istemci: LLMIstemci, bolum: Bolum):
        self.istemci = istemci
        self.bolum = bolum

    def oner(
        self,
        kosullar: list[Kosul],
        celisen_indeksler: list[int],
        temel_kurallar_cozumsuz: bool = False,
    ) -> UzlasmaOnerisi:
        celisen_indeksler = [i for i in celisen_indeksler if 0 <= i < len(kosullar)]
        celisenler = [kosullar[i] for i in celisen_indeksler]
        ciftler = [
            (k.kaynak_metin or k.tip, json.dumps(k.model_dump(), ensure_ascii=False))
            for k in celisenler
        ]
        yapisal = bool(celisenler)
        mesajlar = [
            {"role": "system", "content": istemler.uzlastirici_sistem_istemi(self.bolum, yapisal)},
            {
                "role": "user",
                "content": istemler.uzlastirici_kullanici_istemi(ciftler, temel_kurallar_cozumsuz),
            },
        ]
        try:
            cevap = json_ayikla(
                self.istemci.sohbet(mesajlar, _YAPISAL_SEMA if yapisal else _METIN_SEMASI)
            )
            aciklama = str(cevap.get("aciklama", "")).strip()
            degisiklikler: list[OneriDegisikligi] = []
            for ham in cevap.get("oneriler") or []:
                if yapisal:
                    d = degisiklik_oku(ham, celisen_indeksler, kosullar, self.bolum)
                elif str(ham).strip():
                    d = OneriDegisikligi(
                        str(ham).strip(), durum="denetlenemez", neden="Sorun bölüm verisinde."
                    )
                else:
                    d = None
                # Aynı değişikliği iki kez önermek bir şey katmaz; ilki kalır.
                if d is not None and not any(_ayni_degisiklik(d, o) for o in degisiklikler):
                    degisiklikler.append(d)
            if aciklama and degisiklikler:
                return UzlasmaOnerisi(aciklama, [d.metin for d in degisiklikler], degisiklikler)
        except Exception:
            pass
        return self._yedek(celisenler, temel_kurallar_cozumsuz)

    @staticmethod
    def _yedek(celisenler: list[Kosul], temel_kurallar_cozumsuz: bool) -> UzlasmaOnerisi:
        """LLM çalışmazsa deterministik öneriler (çözücüyle denenmez; panel düğmeleri aynı işi görür)."""
        if celisenler:
            aciklama = (
                "Şu koşullar birlikte sağlanamıyor: "
                + "; ".join(f"'{k.kaynak_metin or k.tip}'" for k in celisenler)
                + "."
            )
        else:
            aciklama = "Verilen koşullarla çözüm bulunamadı."
        oneriler = [
            f"'{k.kaynak_metin or k.tip}' koşulu tercihe çevrilebilir veya kaldırılabilir."
            for k in celisenler
        ]
        if temel_kurallar_cozumsuz:
            oneriler.append(
                "Koşullar olmadan bile çözüm yok: derslik kapasitesi, ders saatleri ve hoca "
                "yükü gibi bölüm verisi gözden geçirilmeli."
            )
        return UzlasmaOnerisi(aciklama, oneriler)
