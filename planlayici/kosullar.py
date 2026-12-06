"""Koşul şeması: LLM ajanları ile çözücü arasındaki sözleşme.

Ayrıştırıcı ajan Türkçe isteği bu modellere çevirir, çözücü bu modelleri kısıta
dönüştürür, değerlendirme bu modelleri altın (beklenen) koşullarla karşılaştırır.
Açıklama ve örnekler: docs/KOSUL_SEMASI.md

Kanonik yazım kuralları (yorumlama doğruluğu ölçümü buna dayanır):
- "sabah" → saatler [9, 10, 11, 12]; "öğleden sonra" → [13, 14, 15, 16]
- Belirli bir gün tamamen boş isteniyorsa → `zaman_yasak` (gunler=[o gün], saatler=None)
  `bos_gun` yalnızca gün belirtilmeden "bir gün boş olsun" denince kullanılır.
- `None` "hepsi" demektir: gunler=None → tüm günler, saatler=None → tüm saatler.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from planlayici.alan import Bolum, Gun

HedefTuru = Literal["hoca", "ders", "grup"]
KisiHedefTuru = Literal["hoca", "grup"]
SaatDegeri = Annotated[int, Field(ge=9, le=16)]


class _KosulTemel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        # LLM'e verilen JSON Schema'da tüm alanlar zorunlu görünsün (bkz. llm_json_semasi)
        json_schema_serialization_defaults_required=True,
    )

    zorunlu: bool = Field(
        default=True,
        description="true: kesin kural (sağlanmazsa çözüm yok). false: tercih (mümkünse sağlanır).",
    )
    agirlik: int = Field(
        default=5, ge=1, le=10, description="Tercihin önemi (1-10). Zorunlu koşulda yok sayılır."
    )
    kaynak_metin: str = Field(
        default="", description="Koşulun çıkarıldığı Türkçe ifade, olduğu gibi."
    )


class _ZamanKumesi(_KosulTemel):
    hedef_turu: HedefTuru
    hedef_id: str
    gunler: list[Gun] | None = Field(default=None, description="null: tüm günler")
    saatler: list[SaatDegeri] | None = Field(
        default=None, description="Dilim başlangıç saatleri (9-16). null: tüm saatler"
    )

    @model_validator(mode="after")
    def _bos_degil(self):
        if self.gunler is None and self.saatler is None:
            raise ValueError("gunler ve saatler ikisi birden null olamaz")
        if self.gunler == [] or self.saatler == []:
            raise ValueError("gunler/saatler boş liste olamaz; 'hepsi' için null kullanın")
        return self


class ZamanYasak(_ZamanKumesi):
    """Hedefin (hoca/ders/grup) hiçbir ders saati bu gün×saat dilimlerine konmaz.

    Örnek: "Ahmet Hoca cuma günleri gelemiyor" → hedef hoca, gunler=["Cuma"], saatler=null
    """

    tip: Literal["zaman_yasak"] = "zaman_yasak"


class ZamanZorunlu(_ZamanKumesi):
    """Hedefin tüm ders saatleri yalnızca bu gün×saat dilimlerinde olur.

    Örnek: "Veritabanı labı perşembe olsun" → hedef ders, gunler=["Perşembe"], saatler=null
    """

    tip: Literal["zaman_zorunlu"] = "zaman_zorunlu"


class DersBlok(_KosulTemel):
    """Dersin işlendiği her gün tam `blok_uzunlugu` saat art arda işlenir.

    Haftalık saat blok uzunluğuna tam bölünmelidir. 4 saatlik ders: blok 2 → iki ayrı günde
    2+2 (aynı gün 4 saat art arda OLMAZ); blok 4 → tek günde 4 saat.
    Örnek: "Algoritma Analizi ikişer saat blok halinde işlensin" → blok_uzunlugu=2
    """

    tip: Literal["ders_blok"] = "ders_blok"
    ders_id: str
    blok_uzunlugu: int = Field(ge=2, le=8)


class DersDerslik(_KosulTemel):
    """Dersin tüm saatleri belirtilen derslikte yapılır."""

    tip: Literal["ders_derslik"] = "ders_derslik"
    ders_id: str
    derslik_id: str


class GunlukMaxSaat(_KosulTemel):
    """Hocanın / grubun bir günde en fazla `max_saat` saat dersi olur."""

    tip: Literal["gunluk_max_saat"] = "gunluk_max_saat"
    hedef_turu: KisiHedefTuru
    hedef_id: str
    max_saat: int = Field(ge=1, le=8)


class BosGun(_KosulTemel):
    """Hocanın / grubun haftada en az bir günü tamamen boş olur (gün belirtilmeden)."""

    tip: Literal["bos_gun"] = "bos_gun"
    hedef_turu: KisiHedefTuru
    hedef_id: str


class AyniGunOlmasin(_KosulTemel):
    """Listelenen derslerden hiçbir ikisi aynı gün işlenmez."""

    tip: Literal["ayni_gun_olmasin"] = "ayni_gun_olmasin"
    ders_idler: list[str] = Field(min_length=2)


Kosul = Annotated[
    Union[ZamanYasak, ZamanZorunlu, DersBlok, DersDerslik, GunlukMaxSaat, BosGun, AyniGunOlmasin],
    Field(discriminator="tip"),
]

KOSUL_TIPLERI: dict[str, type[_KosulTemel]] = {
    "zaman_yasak": ZamanYasak,
    "zaman_zorunlu": ZamanZorunlu,
    "ders_blok": DersBlok,
    "ders_derslik": DersDerslik,
    "gunluk_max_saat": GunlukMaxSaat,
    "bos_gun": BosGun,
    "ayni_gun_olmasin": AyniGunOlmasin,
}


class KosulListesi(BaseModel):
    """LLM'in döndürdüğü yapı: bir veya birden fazla istekten çıkan koşullar."""

    model_config = ConfigDict(extra="forbid")
    kosullar: list[Kosul]


# --- Yardımcılar -----------------------------------------------------------------


def llm_json_semasi() -> dict:
    """LLM yapılandırılmış çıktısı (response_format) için JSON Schema."""
    return KosulListesi.model_json_schema(mode="serialization")


def kosullari_ayristir(veri: str | dict | list) -> list[Kosul]:
    """JSON metni / sözlük / liste → doğrulanmış koşul listesi (hatalıysa ValidationError)."""
    if isinstance(veri, str):
        veri = json.loads(veri)
    if isinstance(veri, list):
        veri = {"kosullar": veri}
    return KosulListesi.model_validate(veri).kosullar


def kanonik(kosul: _KosulTemel) -> str:
    """Karşılaştırma anahtarı: anlamı aynı iki koşul aynı metni verir.

    `kaynak_metin` ve `agirlik` dışarıda bırakılır (yorumla değişen, anlamı değiştirmeyen
    alanlar); listeler sıralanır.
    """
    d = kosul.model_dump(exclude={"kaynak_metin", "agirlik"})
    for k, v in d.items():
        if isinstance(v, list):
            d[k] = sorted(v)
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def referans_hatalari(kosul: _KosulTemel, bolum: Bolum) -> list[str]:
    """Koşulun bölüm verisiyle tutarlılığı: adı geçen id'ler var mı, değerler uygulanabilir mi?

    Boş liste → sorun yok. Doğrulayıcı ajan bu mesajları ayrıştırıcıya geri bildirim yapar.
    """
    hatalar: list[str] = []
    hocalar = {h.id for h in bolum.hocalar}
    dersler = {d.id for d in bolum.dersler}
    gruplar = {g.id for g in bolum.gruplar}
    derslikler = {r.id for r in bolum.derslikler}
    kume = {"hoca": hocalar, "ders": dersler, "grup": gruplar}

    hedef_turu = getattr(kosul, "hedef_turu", None)
    if hedef_turu is not None and kosul.hedef_id not in kume[hedef_turu]:
        hatalar.append(f"{hedef_turu} '{kosul.hedef_id}' bölümde yok")

    if isinstance(kosul, (DersBlok, DersDerslik)) and kosul.ders_id not in dersler:
        hatalar.append(f"ders '{kosul.ders_id}' bölümde yok")

    if isinstance(kosul, DersBlok) and kosul.ders_id in dersler:
        saat = bolum.ders(kosul.ders_id).haftalik_saat
        if saat % kosul.blok_uzunlugu != 0:
            hatalar.append(
                f"{kosul.ders_id} haftada {saat} saat; {kosul.blok_uzunlugu} saatlik bloklara bölünemez"
            )

    if isinstance(kosul, DersDerslik):
        if kosul.derslik_id not in derslikler:
            hatalar.append(f"derslik '{kosul.derslik_id}' bölümde yok")
        elif kosul.ders_id in dersler:
            ders = bolum.ders(kosul.ders_id)
            if bolum.derslik(kosul.derslik_id) not in bolum.uygun_derslikler(ders):
                hatalar.append(
                    f"{kosul.derslik_id} dersliği {kosul.ders_id} için tür/kapasite olarak uygun değil"
                )

    if isinstance(kosul, AyniGunOlmasin):
        for d in kosul.ders_idler:
            if d not in dersler:
                hatalar.append(f"ders '{d}' bölümde yok")
        if len(set(kosul.ders_idler)) != len(kosul.ders_idler):
            hatalar.append("ders listesinde tekrar var")

    return hatalar
