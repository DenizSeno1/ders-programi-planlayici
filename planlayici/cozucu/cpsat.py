"""OR-Tools CP-SAT ile ders programi cozucusu (LLM yok, deterministik).

Model: x[ders, gun, saat, derslik] ikili degiskenleri; y[ders, gun, saat] = toplam x.
Temel kurallar her zaman kesindir. Her kullanici kosulu icin bir e_i degiskeni vardir:
kosulun kisitlari yalnizca e_i dogruysa gecerlidir. Zorunlu kosullarda e_i = 1 sabitlenir;
tercihler amac fonksiyonunda cezalanir. Cozumsuzlukta celisen minimal zorunlu kume silme
yontemiyle bulunur (her adimda bir kosul cikarilip yeniden cozulur).

Istege bagli kalite asamasi (kalite=True): cozum bulunduktan sonra ikinci bir cozumde program
kalitesi iyilestirilir. Tercih cezasi ilk cozumdekinden kotu olamaz; kalite cezasi tercihlerden
kesin olarak sonra gelir (amac = M * tercih cezasi + kalite cezasi, M > en buyuk kalite cezasi).
Kalite cezasi uc parcadir, her biri 1 puan:
  - derslik degisimi: dersin kullandigi her ek derslik
  - parcali gun: dersin ayni gundeki her ek blogu (9-10 ve 14-15 gibi)
  - tek saatlik parca: iki yani da bos olan tek ders saati
Ayni olcutler cozucuden bagimsiz olarak planlayici/degerlendirme/kalite.py'de hesaplanir.

Önceki programı koruma (onceki=program): koşullar değişince program baştan kurulmaz, elde olandan en
az uzaklaşan program aranır. İlk çözümün durumu ve tercih cezası değişmez; onlardan sonra sırayla
  1. saati değişen ders sayısı, 2. yalnızca dersliği değişen ders sayısı,
  3. kalite cezası (kalite=True ise), 4. taşınan ders saati, 5. alışılmış dersliğinin dışındaki ders saati
enazlanır. Birim saat değil derstir: haftada üç saatin biri de üçü de taşınsa dersi alanlara duyurulur;
taşınacak dersin saatleri de bölünmeden toplu kalabilsin. Ayrıntı ve ölçüm: docs/YENIDEN_PLANLAMA.md.
Aynı sayılar çözücüden bağımsız olarak planlayici/degerlendirme/degisim.py'de hesaplanır.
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
    # kalite=True ise donen programin kalite cezasi (bkz. modul aciklamasi), yoksa None
    kalite_cezasi: int | None = None
    kalite_sure_sn: float = 0.0
    # onceki verildiyse dönen programın ona göre değişimi, yoksa None
    saati_degisen_ders: int | None = None  # en az bir saati başka gün ya da saate geçen ders
    dersligi_degisen_ders: int | None = None  # saatleri aynı kalan, yalnızca dersliği değişen ders
    tasinan_saat: int | None = None
    dersligi_degisen_saat: int | None = None  # alışılmış dersliğinin dışındaki ders saati (bkz. _alisilmis_mi)
    degisim_kanitli: bool = False  # bundan az dersi değiştiren çözüm olmadığı kanıtlandı mı
    degisim_sure_sn: float = 0.0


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


def _kalite_cezasi(k: _Kurulum, bolum: Bolum) -> tuple[cp_model.LinearExprT, int]:
    """Program kalitesi cezasi (amac ifadesi) ve alabilecegi en buyuk deger.

    Yardimci degiskenler yalnizca alttan sinirlanir: amac degeri gercek cezanin ust siniridir,
    en iyi cozumde ona esittir. Iki yonden sinirlanan (kesin) bicim aramada belirgin kotu sonuc
    verdi (docs/PROGRAM_KALITESI.md); raporlanan ceza bu yuzden programdan hesaplanir
    (_kalite_hesapla).
    """
    m = k.model
    gunler = range(len(GUNLER))
    terimler: list = []
    ust = 0
    for d in bolum.dersler:
        odalar = [r.id for r in bolum.uygun_derslikler(d)]
        if len(odalar) > 1:  # derslik degisimi: kullanilan derslik sayisi - 1
            kullanilan = []
            for r in odalar:
                o = m.new_bool_var(f"oda_{d.id}_{r}")
                for g in gunler:
                    for s in SAATLER:
                        m.add(k.x[(d.id, g, s, r)] <= o)
                kullanilan.append(o)
            terimler.append(sum(kullanilan) - 1)
            ust += len(odalar) - 1
        for g in gunler:
            ys = [k.y[(d.id, g, s)] for s in SAATLER]
            baslar = []
            for i, y in enumerate(ys):
                onceki = ys[i - 1] if i > 0 else 0
                sonraki = ys[i + 1] if i + 1 < len(ys) else 0
                b = m.new_bool_var(f"bas_{d.id}_{g}_{i}")  # blok baslangici
                m.add(b >= y - onceki)
                baslar.append(b)
                t = m.new_bool_var(f"tek_{d.id}_{g}_{i}")  # tek saatlik parca
                m.add(t >= y - onceki - sonraki)
                terimler.append(t)
            fazla = m.new_int_var(0, len(ys), f"parca_{d.id}_{g}")  # gun icindeki ek blok
            m.add(fazla >= sum(baslar) - 1)
            terimler.append(fazla)
        ust += 2 * d.haftalik_saat  # ek blok sayisi da tek saat sayisi da ders saatini asamaz
    return sum(terimler), ust


def _kalite_hesapla(program: Program) -> int:
    """Programin kalite cezasi: derslik degisimi + gun icindeki ek blok + tek saatlik parca."""
    saatler: dict[tuple[str, str], set[int]] = {}
    derslikler: dict[str, set[str]] = {}
    for a in program.atamalar:
        saatler.setdefault((a.ders_id, a.gun), set()).add(a.saat)
        derslikler.setdefault(a.ders_id, set()).add(a.derslik_id)
    ceza = sum(len(r) - 1 for r in derslikler.values())
    for kume in saatler.values():
        ceza += max(0, sum(1 for s in kume if s - 1 not in kume) - 1)
        ceza += sum(1 for s in kume if s - 1 not in kume and s + 1 not in kume)
    return ceza


def _sabitlenmis_kurulum(
    bolum: Bolum,
    kosullar: list[Kosul],
    zorunlular: list[int],
    tercihler: list[int],
    tercih_cezasi: int,
    imkansizlar: list[int],
) -> tuple[_Kurulum, cp_model.LinearExprT]:
    """Sonraki aşamaların modeli: zorunlular sağlanır, tercih cezası ilk çözümünkini aşamaz."""
    k = _kur(bolum, kosullar, list(range(len(kosullar))))
    for i in zorunlular:
        k.model.add(k.e[i] == 1)
    for i in imkansizlar:
        k.model.add(k.e[i] == 0)
    tercih = sum(kosullar[i].agirlik * (1 - k.e[i]) for i in tercihler)
    if tercihler:
        k.model.add(tercih <= tercih_cezasi)
    return k, tercih


def _dilimler(program: Program) -> set[tuple[str, int, int, str]]:
    """Programın atamaları, modelin x anahtarlarıyla: (ders, gün sırası, saat, derslik)."""
    return {(a.ders_id, _GUN_IDX[a.gun], a.saat, a.derslik_id) for a in program.atamalar}


def _alisilmis_mi(eski: set):
    """(ders, gün, saat, derslik) alışılmış yerinde mi? None: ders eski programda yok.

    Yerinde kalan saat için eski dersliği, taşınan saat için dersin eskiden kullandığı dersliklerden biri.
    """
    derslikler: dict = {}
    for d, g, s, r in eski:
        derslikler.setdefault((d, g, s), set()).add(r)
        derslikler.setdefault(d, set()).add(r)

    def alisilmis(a: tuple[str, int, int, str]) -> bool | None:
        return a[3] in derslikler.get(a[:3], derslikler[a[0]]) if a[0] in derslikler else None

    return alisilmis


def _degisim_say(eski: set, yeni: set) -> tuple[int, int, int, int]:
    """(saati değişen ders, yalnızca dersliği değişen ders, taşınan saat, alışılmış dersliğinin dışındaki
    saat); eskide olmayan ders sayılmaz."""
    yeni_dilimler = {a[:3] for a in yeni}
    tasinan = {a[:3] for a in eski} - yeni_dilimler
    saati = {d for d, _, _ in tasinan}
    dersligi = {a[0] for a in eski - yeni} - saati
    alisilmis = _alisilmis_mi(eski)
    return len(saati), len(dersligi), len(tasinan), sum(alisilmis(a) is False for a in yeni)


def _degisim_ifadeleri(
    k: _Kurulum, bolum: Bolum, eski: set
) -> tuple[cp_model.LinearExprT, cp_model.LinearExprT, int]:
    """Önceki programa uzaklık: (ders puanı, saat puanı, saat puanının en büyük değeri).

    Ders puanı = (ders sayısı + 1) * saati değişen ders + değişen ders: saati değişen ders her zaman
    önce gelir, eşitlikte dersliği değişen ders sayısı enazlanır. Saat puanı da öyle: önce taşınan saat,
    eşitlikte alışılmış dersliğinin dışındaki saat (saati değişen dersin dersliği boş yere değişmesin).
    Yardımcı değişkenler yalnızca alttan sınırlanır; enazlandıkları için en iyi çözümde gerçek değere
    eşittirler.
    """
    m = k.model
    dilimler = sorted({a[:3] for a in eski if a[:3] in k.y})  # sıralı: model her çalıştırmada aynı kurulsun
    dersler = sorted({d for d, _, _ in dilimler})
    saati = {d: m.new_bool_var(f"saati_{d}") for d in dersler}
    degisen = {d: m.new_bool_var(f"degisen_{d}") for d in dersler}
    for d, g, s in dilimler:
        m.add(saati[d] >= 1 - k.y[(d, g, s)])
    for a in sorted(eski):
        if a[0] in degisen:
            m.add(degisen[a[0]] >= (1 - k.x[a] if a in k.x else 1))
    ders_puani = sum((len(dersler) + 1) * saati[d] + degisen[d] for d in dersler)
    alisilmis = _alisilmis_mi(eski)
    disarida = sum(x for a, x in k.x.items() if alisilmis(a) is False)
    disarida_ust = sum(d.haftalik_saat for d in bolum.dersler if d.id in degisen)
    saat_puani = (disarida_ust + 1) * sum(1 - k.y[a] for a in dilimler) + disarida
    return ders_puani, saat_puani, (disarida_ust + 1) * len(dilimler) + disarida_ust


def _degisimi_azalt(
    bolum: Bolum,
    kosullar: list[Kosul],
    zorunlular: list[int],
    tercihler: list[int],
    ilk: dict,
    tercih_cezasi: int,
    eski: set,
    sinir: float,
    tohum: int,
    num_workers: int,
    imkansizlar: list[int] = (),
) -> tuple[_Kurulum, cp_model.CpSolver, int, bool] | None:
    """Ara çözüm: tercih cezası <= ilk çözümünkü, amaç önceki programdan en az uzaklaşmak.

    Dönenler: model, çözücü, ulaşılan ders puanı (kalite aşaması bunu aşamaz) ve en az olduğunun
    kanıtlanıp kanıtlanmadığı. İlk çözüm ipucudur; süre kalite aşamasındaki gibi deterministiktir.
    """
    k = _sabitlenmis_kurulum(bolum, kosullar, zorunlular, tercihler, tercih_cezasi, imkansizlar)[0]
    puan, saat, saat_ust = _degisim_ifadeleri(k, bolum, eski)
    k.model.minimize((saat_ust + 1) * puan + saat)
    for anahtar, deger in ilk.items():
        k.model.add_hint(k.x[anahtar], deger)
    solver = cp_model.CpSolver()
    _parametreler(solver, 4 * sinir, tohum, num_workers)
    solver.parameters.max_deterministic_time = max(sinir, 0.1)
    durum = solver.solve(k.model)
    if durum not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return k, solver, solver.value(puan), durum == cp_model.OPTIMAL


def _kaliteyi_iyilestir(
    bolum: Bolum,
    kosullar: list[Kosul],
    zorunlular: list[int],
    tercihler: list[int],
    ilk: dict,
    tercih_cezasi: int,
    sinir: float,
    tohum: int,
    num_workers: int,
    imkansizlar: list[int] = (),
    eski: set | None = None,
    degisim_puani: int = 0,
) -> tuple[_Kurulum, cp_model.CpSolver] | None:
    """Ikinci cozum: tercih cezasi <= ilk cozumunku, amac once tercih sonra kalite.

    Ilk cozum ipucu olarak verilir. Sure deterministik zamanla sinirlanir: num_workers=1 ve sabit
    tohumla sonuc makinenin hizina ve yukune bagli degildir (baska bir isletim sisteminde cozucu baska
    bir program bulabilir). Duvar saati siniri yalnizca emniyet icindir.
    imkansizlar: zorunlularla birlikte hicbir programda saglanamayan tercihler (0'a sabitlenir).
    eski verilirse onceki programa gore degisim, degisim_puani'ni asamaz (bkz. _degisim_ifadeleri);
    kalite cezasi esitse saat puani dusuk olan program secilir. Iyilestirme bulunamazsa None.
    """
    k, tercih = _sabitlenmis_kurulum(bolum, kosullar, zorunlular, tercihler, tercih_cezasi, imkansizlar)
    kalite, ust = _kalite_cezasi(k, bolum)
    amac = (ust + 1) * tercih + kalite
    if eski is not None:
        puan, saat, saat_ust = _degisim_ifadeleri(k, bolum, eski)
        k.model.add(puan <= degisim_puani)
        amac = (saat_ust + 1) * amac + saat
    k.model.minimize(amac)
    for anahtar, deger in ilk.items():
        k.model.add_hint(k.x[anahtar], deger)
    solver = cp_model.CpSolver()
    _parametreler(solver, 4 * sinir, tohum, num_workers)
    solver.parameters.max_deterministic_time = max(sinir, 0.1)
    durum = solver.solve(k.model)
    if durum not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return k, solver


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


def _zorunlu_cozum(
    bolum: Bolum,
    kosullar: list[Kosul],
    idxler: list[int],
    sinir: float,
    tohum: int,
    num_workers: int,
) -> tuple[bool | None, dict | None]:
    """Verilen koşullar (hepsi zorunlu sayilarak) birlikte saglanabilir mi? None: belirsiz.

    Saglanabiliyorsa bulunan atama da (x degiskenleri) doner; tercihli aramaya ipucu olur.
    """
    k = _kur(bolum, kosullar, idxler)
    for i in idxler:
        k.model.add(k.e[i] == 1)
    solver = cp_model.CpSolver()
    _parametreler(solver, sinir, tohum, num_workers)
    durum = solver.solve(k.model)
    if durum in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return True, {anahtar: int(solver.value(x)) for anahtar, x in k.x.items()}
    if durum == cp_model.INFEASIBLE:
        return False, None
    return None, None


def _tutarli_mi(
    bolum: Bolum,
    kosullar: list[Kosul],
    idxler: list[int],
    sinir: float,
    tohum: int,
    num_workers: int,
) -> bool | None:
    """Verilen koşullar (hepsi zorunlu sayilarak) birlikte saglanabilir mi? None: belirsiz."""
    return _zorunlu_cozum(bolum, kosullar, idxler, sinir, tohum, num_workers)[0]


def zorunlular_saglanabilir_mi(
    bolum: Bolum,
    kosullar: list[Kosul],
    zaman_siniri_sn: float = 10.0,
    tohum: int = 0,
    num_workers: int = 1,
) -> bool | None:
    """Temel kurallar ve zorunlu koşullar birlikte sağlanabilir mi? None: süre içinde belirsiz.

    Tercihler yok sayılır: tercih hiçbir zaman programı imkânsız kılmaz, yalnızca cezasını
    artırır. "Bu koşullarla program kurulur mu?" sorusunun kesin cevabı budur; amaç ifadesi
    olmadığı için tek bir uygunluk araması yeter (öneri denetimi bunu kullanır).
    """
    zorunlular = [i for i, k in enumerate(kosullar) if k.zorunlu]
    return _tutarli_mi(bolum, kosullar, zorunlular, zaman_siniri_sn, tohum, num_workers)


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
    kalite: bool = False,
    kalite_siniri_sn: float = 15.0,
    zorunlu_ipucu: bool = False,
    onceki: Program | None = None,
    degisim_siniri_sn: float = 10.0,
) -> CozumSonucu:
    """Temel kurallar + zorunlu kosullar altinda programi cozer; tercihlerin cezasini enazlar.

    num_workers=1 ve sabit tohumla sonuc ayni bilgisayarda tekrarlanabilir. kalite=True ise cozum bulunduktan sonra
    program kalitesi en cok kalite_siniri_sn (deterministik zaman) boyunca iyilestirilir; cozumsuz
    durumda kalite asamasi calismaz, sonuc ayni kalir.

    zorunlu_ipucu=True ise tercih varken once iki on adim calisir. (1) Yalniz zorunlu kosullarla
    bir program aranir ve tercihli aramaya ipucu olarak verilir: zorunlular saglanabildigi surece sure
    dolsa da bir program doner. (2) Zorunlularla birlikte tek basina bile saglanamayan tercih hicbir
    programda saglanamaz; degiskeni bastan 0'a sabitlenir. En iyi cozum degismez, arama kisalir.
    Celiskinin parcasi olan bir kosul tercihe cevrildiginde tek is parcacikli arama o tercihi
    saglamaya ugrasirken 30 sn'yi doldurabiliyordu. Panel bunu kullanir; deneyler varsayilanla
    (False) eski sonuclarini aynen uretir.

    onceki verilirse program ondan en az uzaklaşacak biçimde seçilir (modül açıklaması): en çok
    degisim_siniri_sn (deterministik zaman) süren bir ara aşama eklenir, kalite aşaması bulunan değişimi
    aşamaz. Çözüm yoksa sonuç aynıdır. Verilmezse (deneyler) hiçbir şey değişmez.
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

    durum, sinir, imkansizlar = None, zaman_siniri_sn, []
    if zorunlu_ipucu and tercihler:
        tutarli, ipucu = _zorunlu_cozum(
            bolum, kosullar, zorunlular, zaman_siniri_sn, tohum, num_workers
        )
        if tutarli is False:  # zorunlular tek başına çözümsüzse tercihler bir şey değiştirmez
            durum = cp_model.INFEASIBLE
        else:
            if ipucu is not None:
                for anahtar, deger in ipucu.items():
                    k.model.add_hint(k.x[anahtar], deger)
            for i in tercihler:
                kalan = zaman_siniri_sn - gecen()
                if kalan < 1.0:
                    break
                deneme = zorunlular + [i]
                if _tutarli_mi(bolum, kosullar, deneme, min(kalan / 2, 5.0), tohum, num_workers) is False:
                    imkansizlar.append(i)
                    k.model.add(k.e[i] == 0)
        sinir = zaman_siniri_sn - gecen()
    if durum is None:
        solver = cp_model.CpSolver()
        _parametreler(solver, sinir, tohum, num_workers)
        durum = solver.solve(k.model)

    if durum in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        program = _program(k, solver)
        saglanmayan = [i for i in tercihler if not solver.value(k.e[i])]
        ceza = sum(kosullar[i].agirlik for i in saglanmayan)
        ilk = {anahtar: int(solver.value(x)) for anahtar, x in k.x.items()}
        eski, degisim_puani, kanitli, degisim_sure = None, 0, False, 0.0
        if onceki is not None:
            # Bölümden silinmiş bir dersin eski yeri değişim sayılmaz
            dersler = {d.id for d in bolum.dersler}
            eski = onceki_dilimler = {a for a in _dilimler(onceki) if a[0] in dersler}
            degisim_baslangic = time.monotonic()
            yakin = _degisimi_azalt(
                bolum, kosullar, zorunlular, tercihler, ilk, ceza, eski, degisim_siniri_sn, tohum,
                num_workers, imkansizlar,
            )
            if yakin is None:  # süre yetmedi: ilk program kalır, kalite aşaması serbesttir
                eski = None
            else:
                k2, solver2, degisim_puani, kanitli = yakin
                program = _program(k2, solver2)
                saglanmayan = [i for i in tercihler if not solver2.value(k2.e[i])]
                ceza = sum(kosullar[i].agirlik for i in saglanmayan)
                ilk = {anahtar: int(solver2.value(x)) for anahtar, x in k2.x.items()}
            degisim_sure = time.monotonic() - degisim_baslangic
        kalite_cezasi, kalite_sure = None, 0.0
        if kalite:
            kalite_cezasi = _kalite_hesapla(program)
        # Önceki program olduğu gibi kalabildiyse kalite aşamasının değiştirebileceği bir şey yoktur
        if kalite and (eski is None or _dilimler(program) != eski):
            kalite_baslangic = time.monotonic()
            iyi = _kaliteyi_iyilestir(
                bolum, kosullar, zorunlular, tercihler, ilk, ceza, kalite_siniri_sn, tohum, num_workers,
                imkansizlar, eski, degisim_puani,
            )
            kalite_sure = time.monotonic() - kalite_baslangic
            if iyi is not None:
                k2, solver2 = iyi
                program2 = _program(k2, solver2)
                saglanmayan2 = [i for i in tercihler if not solver2.value(k2.e[i])]
                ceza2 = sum(kosullar[i].agirlik for i in saglanmayan2)
                kalite2 = _kalite_hesapla(program2)
                saat, saat2 = (_degisim_say(eski, _dilimler(p))[2:] if eski else () for p in (program, program2))
                # Amac gercek cezanin ust siniri oldugu icin yeni program gercekte daha kotu
                # olabilir; o zaman ilk program kalir.
                if (ceza2, kalite2, *saat2) <= (ceza, kalite_cezasi, *saat):
                    program, saglanmayan, ceza, kalite_cezasi = program2, saglanmayan2, ceza2, kalite2
        saati = dersligi = tasinan = derslik_saati = None
        if onceki is not None:
            saati, dersligi, tasinan, derslik_saati = _degisim_say(onceki_dilimler, _dilimler(program))
        return CozumSonucu(
            durum="cozuldu",
            program=program,
            saglanmayan_tercihler=saglanmayan,
            ceza=ceza,
            sure_sn=gecen(),
            kalite_cezasi=kalite_cezasi,
            kalite_sure_sn=kalite_sure,
            saati_degisen_ders=saati,
            dersligi_degisen_ders=dersligi,
            tasinan_saat=tasinan,
            dersligi_degisen_saat=derslik_saati,
            degisim_kanitli=kanitli,
            degisim_sure_sn=degisim_sure,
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
