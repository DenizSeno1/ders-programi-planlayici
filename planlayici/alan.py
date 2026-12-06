"""Alan modeli: ders, hoca, derslik, öğrenci grubu, zaman dilimi ve program.

Zaman ızgarası: 5 gün × 8 saatlik dilim. Her dilim, başlangıç saatiyle gösterilir
(9 → 09:00–10:00, ..., 16 → 16:00–17:00). Bir dersin her haftalık saati ayrı bir
dilime atanır.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# --- Zaman ---------------------------------------------------------------------

GUNLER: tuple[str, ...] = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma")
SAATLER: tuple[int, ...] = tuple(range(9, 17))  # 9..16 → 8 dilim

Gun = Literal["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]

# Türkçe ifadelerin kanonik karşılıkları (istemlerde ve test setinde aynı kullanılır)
SABAH: tuple[int, ...] = (9, 10, 11, 12)
OGLEDEN_SONRA: tuple[int, ...] = (13, 14, 15, 16)

DerslikTuru = Literal["sinif", "lab"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- Varlıklar -----------------------------------------------------------------


class Hoca(_Model):
    id: str
    ad: str


class Derslik(_Model):
    id: str
    ad: str
    kapasite: int = Field(gt=0)
    tur: DerslikTuru = "sinif"


class Grup(_Model):
    """Aynı dersleri birlikte alan öğrenci grubu (ör. 2. sınıf)."""

    id: str
    ad: str
    ogrenci_sayisi: int = Field(gt=0)


class Ders(_Model):
    id: str  # ders kodu, ör. BMT201
    ad: str
    hoca_id: str
    grup_id: str
    haftalik_saat: int = Field(ge=1, le=8)
    derslik_turu: DerslikTuru = "sinif"


class Bolum(_Model):
    """Bir bölümün programlanacak tüm verisi."""

    ad: str
    hocalar: list[Hoca]
    derslikler: list[Derslik]
    gruplar: list[Grup]
    dersler: list[Ders]

    @model_validator(mode="after")
    def _referanslar(self) -> "Bolum":
        for ad, liste in (
            ("hoca", self.hocalar),
            ("derslik", self.derslikler),
            ("grup", self.gruplar),
            ("ders", self.dersler),
        ):
            idler = [x.id for x in liste]
            if len(idler) != len(set(idler)):
                raise ValueError(f"Tekrarlanan {ad} id'si var: {idler}")
        hoca_idleri = {h.id for h in self.hocalar}
        grup_idleri = {g.id for g in self.gruplar}
        for d in self.dersler:
            if d.hoca_id not in hoca_idleri:
                raise ValueError(f"{d.id}: bilinmeyen hoca {d.hoca_id}")
            if d.grup_id not in grup_idleri:
                raise ValueError(f"{d.id}: bilinmeyen grup {d.grup_id}")
        return self

    # --- Erişim yardımcıları (id yoksa StopIteration yerine KeyError) ---
    def _bul(self, liste, id: str, ad: str):
        for x in liste:
            if x.id == id:
                return x
        raise KeyError(f"Bilinmeyen {ad}: {id}")

    def hoca(self, id: str) -> Hoca:
        return self._bul(self.hocalar, id, "hoca")

    def derslik(self, id: str) -> Derslik:
        return self._bul(self.derslikler, id, "derslik")

    def grup(self, id: str) -> Grup:
        return self._bul(self.gruplar, id, "grup")

    def ders(self, id: str) -> Ders:
        return self._bul(self.dersler, id, "ders")

    def hoca_dersleri(self, hoca_id: str) -> list[Ders]:
        return [d for d in self.dersler if d.hoca_id == hoca_id]

    def grup_dersleri(self, grup_id: str) -> list[Ders]:
        return [d for d in self.dersler if d.grup_id == grup_id]

    def uygun_derslikler(self, ders: Ders) -> list[Derslik]:
        """Türü ve kapasitesi derse uyan derslikler (temel kural)."""
        mevcut = self.grup(ders.grup_id).ogrenci_sayisi
        return [
            r for r in self.derslikler if r.tur == ders.derslik_turu and r.kapasite >= mevcut
        ]

    def ozet(self) -> str:
        """LLM istemlerine konacak kısa, okunur veri özeti (id ↔ ad eşlemesi)."""
        satirlar = [f"Bölüm: {self.ad}", "", "Hocalar:"]
        satirlar += [f"- {h.id}: {h.ad}" for h in self.hocalar]
        satirlar += ["", "Öğrenci grupları:"]
        satirlar += [f"- {g.id}: {g.ad} ({g.ogrenci_sayisi} öğrenci)" for g in self.gruplar]
        satirlar += ["", "Derslikler:"]
        satirlar += [f"- {r.id}: {r.ad} ({r.tur}, {r.kapasite} kişilik)" for r in self.derslikler]
        satirlar += ["", "Dersler:"]
        satirlar += [
            f"- {d.id}: {d.ad} | hoca {d.hoca_id} | grup {d.grup_id} | "
            f"haftada {d.haftalik_saat} saat | {d.derslik_turu}"
            for d in self.dersler
        ]
        return "\n".join(satirlar)

    @classmethod
    def yukle(cls, yol: str | Path) -> "Bolum":
        return cls.model_validate(json.loads(Path(yol).read_text(encoding="utf-8")))


# --- Program (çözüm) -------------------------------------------------------------


class Atama(_Model):
    """Bir dersin bir saatlik diliminin gün, saat ve dersliğe yerleşimi."""

    ders_id: str
    gun: Gun
    saat: int = Field(ge=9, le=16)
    derslik_id: str


class Program(_Model):
    atamalar: list[Atama]

    def ders_atamalari(self, ders_id: str) -> list[Atama]:
        return [a for a in self.atamalar if a.ders_id == ders_id]

    def tablo(self, bolum: Bolum, grup_id: str) -> str:
        """Bir grubun haftalık programını düz metin tablo olarak verir."""
        grup_dersleri = {d.id for d in bolum.grup_dersleri(grup_id)}
        hucre: dict[tuple[str, int], str] = {}
        for a in self.atamalar:
            if a.ders_id in grup_dersleri:
                hucre[(a.gun, a.saat)] = f"{a.ders_id}@{a.derslik_id}"
        gen = 16
        satirlar = ["Saat   " + "".join(g.ljust(gen) for g in GUNLER)]
        for s in SAATLER:
            satirlar.append(
                f"{s:02d}:00  " + "".join(hucre.get((g, s), "-").ljust(gen) for g in GUNLER)
            )
        return "\n".join(satirlar)
