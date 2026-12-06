"""OR-Tools CP-SAT ile ders programi cozucusu (LLM yok, deterministik).

Model: x[ders, gun, saat, derslik] ikili degiskenleri; y[ders, gun, saat] = toplam x.
Temel kurallar her zaman kesindir. Her kullanici kosulu icin bir e_i degiskeni vardir:
kosulun kisitlari yalnizca e_i dogruysa gecerlidir. Zorunlu kosullarda e_i = 1 sabitlenir;
tercihler amac fonksiyonunda cezalanir. Cozumsuzlukta celisen minimal zorunlu kume silme
yontemiyle bulunur (her adimda bir kosul cikarilip yeniden cozulur).
"""

from __future__ import annotations

import time
from typing import Literal

from ortools.sat.python import cp_model
from pydantic import BaseModel

from planlayici.alan import GUNLER, SAATLER, Atama, Bolum, Program
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    Kosul,
    ZamanYasak,
    ZamanZorunlu,
)


class CozumSonucu(BaseModel):
    durum: Literal["cozuldu", "cozumsuz", "zaman_asimi"]
    program: Program | None = None
    saglanmayan_tercihler: list[int] = []
    celisen_kosullar: list[int] = []
    temel_kurallar_cozumsuz: bool = False
    ceza: int = 0
    sure_sn: float = 0.0


class _Kurulum:
    """Kurulmus model ve degisken tablolari."""

    def __init__(self) -> None:
        self.model = cp_model.CpModel()
        self.x: dict[tuple[str, int, int, str], cp_model.IntVar] = {}
        self.y: dict[tuple[str, int, int], cp_model.IntVar] = {}
        self.e: dict[int, cp_model.IntVar] = {}
        self.kullanilan: dict[tuple[str, int], cp_model.IntVar] = {}


_GUN_IDX = {g: i for i, g in enumerate(GUNLER)}


def _hedef_dersleri(bolum: Bolum, hedef_turu: str, hedef_id: str) -> list[str]:
    if hedef_turu == "ders":
        bolum.ders(hedef_id)  # yoksa KeyError
        return [hedef_id]
    if hedef_turu == "hoca":
        bolum.hoca(hedef_id)
        return [d.id for d in bolum.hoca_dersleri(hedef_id)]
    bolum.grup(hedef_id)
    return [d.id for d in bolum.grup_dersleri(hedef_id)]


def _temel_kurulum(bolum: Bolum) -> _Kurulum:
    k = _Kurulum()
    m = k.model
    gunler = range(len(GUNLER))
    for d in bolum.dersler:
        for r in bolum.uygun_derslikler(d):
            for g in gunler:
                for s in SAATLER:
                    k.x[(d.id, g, s, r.id)] = m.new_bool_var(f"x_{d.id}_{g}_{s}_{r.id}")
    for d in bolum.dersler:
        rooms = [r.id for r in bolum.uygun_derslikler(d)]
        for g in gunler:
            for s in SAATLER:
                y = m.new_int_var(0, 1, f"y_{d.id}_{g}_{s}")
                m.add(y == sum(k.x[(d.id, g, s, r)] for r in rooms))
                k.y[(d.id, g, s)] = y
        # her ders haftalik saatini tam alir
        m.add(
            sum(k.y[(d.id, g, s)] for g in gunler for s in SAATLER) == d.haftalik_saat
        )
    # derslik cakismasi
    for r in bolum.derslikler:
        for g in gunler:
            for s in SAATLER:
                xs = [k.x[(d.id, g, s, r.id)] for d in bolum.dersler if (d.id, g, s, r.id) in k.x]
                if len(xs) > 1:
                    m.add(sum(xs) <= 1)
    # hoca ve grup cakismasi
    for h in bolum.hocalar:
        ders_idler = [d.id for d in bolum.hoca_dersleri(h.id)]
        if len(ders_idler) > 1:
            for g in gunler:
                for s in SAATLER:
                    m.add(sum(k.y[(i, g, s)] for i in ders_idler) <= 1)
    for gr in bolum.gruplar:
        ders_idler = [d.id for d in bolum.grup_dersleri(gr.id)]
        if len(ders_idler) > 1:
            for g in gunler:
                for s in SAATLER:
                    m.add(sum(k.y[(i, g, s)] for i in ders_idler) <= 1)
    return k


def _kullanilan(k: _Kurulum, ders_id: str, g: int) -> cp_model.IntVar:
    """Dersin o gun islenip islenmedigi (alt sinir: y <= kullanilan)."""
    anahtar = (ders_id, g)
    if anahtar not in k.kullanilan:
        v = k.model.new_bool_var(f"gun_{ders_id}_{g}")
        for s in SAATLER:
            k.model.add(k.y[(ders_id, g, s)] <= v)
        k.kullanilan[anahtar] = v
    return k.kullanilan[anahtar]


def _kosul_ekle(k: _Kurulum, bolum: Bolum, kosul: Kosul, e: cp_model.IntVar) -> None:
    m = k.model
    gunler = range(len(GUNLER))

    if isinstance(kosul, (ZamanYasak, ZamanZorunlu)):
        dersler = _hedef_dersleri(bolum, kosul.hedef_turu, kosul.hedef_id)
        gun_kume = (
            set(gunler) if kosul.gunler is None else {_GUN_IDX[g] for g in kosul.gunler}
        )
        saat_kume = set(SAATLER) if kosul.saatler is None else set(kosul.saatler)
        yasak = isinstance(kosul, ZamanYasak)
        for d in dersler:
            for g in gunler:
                for s in SAATLER:
                    icinde = g in gun_kume and s in saat_kume
                    if icinde == yasak:  # yasak dilim ya da zorunlu kumenin disi
                        m.add(k.y[(d, g, s)] == 0).only_enforce_if(e)

    elif isinstance(kosul, DersBlok):
        bolum.ders(kosul.ders_id)
        uz = kosul.blok_uzunlugu
        d = kosul.ders_id
        for g in gunler:
            baslangic = {}
            for s in SAATLER:
                if s + uz - 1 <= SAATLER[-1]:
                    baslangic[s] = m.new_bool_var(f"blok_{d}_{g}_{s}")
            # gunde en fazla bir blok
            m.add(sum(baslangic.values()) <= 1).only_enforce_if(e)
            for s in SAATLER:
                kapsayan = [b for s0, b in baslangic.items() if s0 <= s <= s0 + uz - 1]
                m.add(k.y[(d, g, s)] == sum(kapsayan)).only_enforce_if(e)

    elif isinstance(kosul, DersDerslik):
        bolum.derslik(kosul.derslik_id)
        bolum.ders(kosul.ders_id)
        for (d, g, s, r), x in k.x.items():
            if d == kosul.ders_id and r != kosul.derslik_id:
                m.add(x == 0).only_enforce_if(e)

    elif isinstance(kosul, GunlukMaxSaat):
        dersler = _hedef_dersleri(bolum, kosul.hedef_turu, kosul.hedef_id)
        for g in gunler:
            m.add(
                sum(k.y[(d, g, s)] for d in dersler for s in SAATLER) <= kosul.max_saat
            ).only_enforce_if(e)

    elif isinstance(kosul, BosGun):
        dersler = _hedef_dersleri(bolum, kosul.hedef_turu, kosul.hedef_id)
        bos = []
        for g in gunler:
            b = m.new_bool_var(f"bos_{kosul.hedef_id}_{g}")
            m.add(sum(k.y[(d, g, s)] for d in dersler for s in SAATLER) == 0).only_enforce_if(
                [e, b]
            )
            bos.append(b)
        m.add_bool_or(bos).only_enforce_if(e)

    elif isinstance(kosul, AyniGunOlmasin):
        for d in kosul.ders_idler:
            bolum.ders(d)
        for g in gunler:
            m.add(sum(_kullanilan(k, d, g) for d in kosul.ders_idler) <= 1).only_enforce_if(e)

    else:  # pragma: no cover
        raise ValueError(f"Bilinmeyen kosul tipi: {kosul!r}")


def _kur(bolum: Bolum, kosullar: list[Kosul], dahil: list[int]) -> _Kurulum:
    k = _temel_kurulum(bolum)
    for i in dahil:
        e = k.model.new_bool_var(f"e_{i}")
        k.e[i] = e
        _kosul_ekle(k, bolum, kosullar[i], e)
    return k


def _parametreler(
    solver: cp_model.CpSolver, sinir: float, tohum: int, num_workers: int
) -> None:
    solver.parameters.max_time_in_seconds = max(sinir, 0.1)
    solver.parameters.random_seed = tohum
    solver.parameters.num_workers = num_workers


def _program(k: _Kurulum, solver: cp_model.CpSolver) -> Program:
    atamalar = [
        Atama(ders_id=d, gun=GUNLER[g], saat=s, derslik_id=r)
        for (d, g, s, r), x in k.x.items()
        if solver.value(x)
    ]
    return Program(atamalar=atamalar)


def _tutarli_mi(
    bolum: Bolum,
    kosullar: list[Kosul],
    idxler: list[int],
    sinir: float,
    tohum: int,
    num_workers: int,
) -> bool | None:
    """Verilen koşullar (hepsi zorunlu sayilarak) birlikte saglanabilir mi? None: belirsiz."""
    k = _kur(bolum, kosullar, idxler)
    for i in idxler:
        k.model.add(k.e[i] == 1)
    solver = cp_model.CpSolver()
    _parametreler(solver, sinir, tohum, num_workers)
    durum = solver.solve(k.model)
    if durum in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return True
    if durum == cp_model.INFEASIBLE:
        return False
    return None


def _celiskiyi_kucult(
    bolum: Bolum,
    kosullar: list[Kosul],
    cekirdek: list[int],
    sinir: float,
    tohum: int,
    num_workers: int,
) -> list[int]:
    """Silme yontemi: elemani cikar, hala cozumsuzse cikarilmis kalir."""
    kalan = list(cekirdek)
    for i in list(cekirdek):
        deneme = [j for j in kalan if j != i]
        if _tutarli_mi(bolum, kosullar, deneme, sinir, tohum, num_workers) is False:
            kalan = deneme
    return sorted(kalan)


def coz(
    bolum: Bolum,
    kosullar: list[Kosul],
    zaman_siniri_sn: float = 30.0,
    tohum: int = 0,
    num_workers: int = 1,
) -> CozumSonucu:
    """Temel kurallar + zorunlu kosullar altinda programi cozer; tercihlerin cezasini enazlar.

    num_workers=1 ve sabit tohumla sonuc tekrarlanabilir.
    """
    baslangic = time.monotonic()

    def gecen() -> float:
        return time.monotonic() - baslangic

    tum = list(range(len(kosullar)))
    k = _kur(bolum, kosullar, tum)
    zorunlular = [i for i in tum if kosullar[i].zorunlu]
    tercihler = [i for i in tum if not kosullar[i].zorunlu]
    # Zorunlular kesin kısıt olarak sabitlenir (assumption değil): böylece presolve
    # sayma türü çelişkileri (ör. 9 saat > 2 gün × 4 saat) anında ispatlar. Assumption
    # ile verildiğinde aynı çelişki zaman aşımına düşüyordu.
    for i in zorunlular:
        k.model.add(k.e[i] == 1)
    if tercihler:
        k.model.minimize(sum(kosullar[i].agirlik * (1 - k.e[i]) for i in tercihler))

    solver = cp_model.CpSolver()
    _parametreler(solver, zaman_siniri_sn, tohum, num_workers)
    durum = solver.solve(k.model)

    if durum in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        saglanmayan = [i for i in tercihler if not solver.value(k.e[i])]
        return CozumSonucu(
            durum="cozuldu",
            program=_program(k, solver),
            saglanmayan_tercihler=saglanmayan,
            ceza=sum(kosullar[i].agirlik for i in saglanmayan),
            sure_sn=gecen(),
        )

    if durum != cp_model.INFEASIBLE:
        return CozumSonucu(durum="zaman_asimi", sure_sn=gecen())

    # --- Cozumsuz: celisen zorunlu kosul kumesi ---
    kalan_sure = lambda: max(zaman_siniri_sn - gecen(), 1.0)  # noqa: E731
    # Önce temel kurallar tek başına çözülebilir mi?
    if not zorunlular or _tutarli_mi(bolum, kosullar, [], kalan_sure(), tohum, num_workers) is False:
        return CozumSonucu(durum="cozumsuz", temel_kurallar_cozumsuz=True, sure_sn=gecen())

    # Silme yöntemi: tüm zorunlulardan başlayıp minimal çelişen kümeye in
    celisen = _celiskiyi_kucult(
        bolum, kosullar, list(zorunlular), kalan_sure(), tohum, num_workers
    )
    return CozumSonucu(durum="cozumsuz", celisen_kosullar=celisen, sure_sn=gecen())
