"""İki program arasındaki değişim: hangi dersler yer değiştirdi? (çözücüden bağımsız)

    d = program_degisimi(bolum, onceki, yeni)
    d["saati_degisen_ders"], d["tasinan_saat"], d["dersler"]

Çözücünün "önceki programı koru" aşamasının (planlayici/cozucu/cpsat.py) enazladığı sayılar burada iki
programdan yeniden hesaplanır; panel "ne değişti?" listesini de buradan alır.

Ölçütler (hepsinde düşük iyi):
  saati_degisen_ders     en az bir saati başka gün ya da saate geçen ders
  dersligi_degisen_ders  saatleri aynı kalan, yalnızca dersliği değişen ders
  tasinan_saat           yeni programda artık ders olmayan eski (ders, gün, saat) dilimi
  dersligi_degisen_saat  alışılmış dersliğinin dışındaki ders saati: yerinde kalan saat eski dersliğinde,
                         taşınan saat dersin eskiden kullandığı dersliklerden birinde değil
"""

from __future__ import annotations

from planlayici.alan import GUNLER, Atama, Bolum, Program

_GUN_SIRASI = {g: i for i, g in enumerate(GUNLER)}


def _sirali(atamalar) -> list[dict]:
    return [
        {"gun": a.gun, "saat": a.saat, "derslik_id": a.derslik_id}
        for a in sorted(atamalar, key=lambda a: (_GUN_SIRASI[a.gun], a.saat, a.derslik_id))
    ]


def program_degisimi(bolum: Bolum, onceki: Program, yeni: Program) -> dict:
    """Bölümün dersleri için iki programın farkı.

    `dersler`: yeri değişen dersler, bölümdeki sırayla. `eski` dersin bıraktığı, `yeni` geçtiği
    yerlerdir; ikisinde de değişmeyen saatler yazılmaz. Bölüm verisi arada değişmiş olabilir: eski
    programda olmayan ders ve bölümden kalkmış ders değişim sayılmaz.
    """
    eski_atamalar: dict[str, set[Atama]] = {}
    yeni_atamalar: dict[str, set[Atama]] = {}
    for program, hedef in ((onceki, eski_atamalar), (yeni, yeni_atamalar)):
        for a in program.atamalar:
            hedef.setdefault(a.ders_id, set()).add(a)

    dersler = []
    tasinan = baska_derslikte = 0
    for d in bolum.dersler:
        eski, simdi = eski_atamalar.get(d.id, set()), yeni_atamalar.get(d.id, set())
        for a in simdi if eski else ():
            yerindeki = {e.derslik_id for e in eski if (e.gun, e.saat) == (a.gun, a.saat)}
            baska_derslikte += a.derslik_id not in (yerindeki or {e.derslik_id for e in eski})
        if eski <= simdi:  # hiçbir yerini bırakmadı
            continue
        eski_dilimler = {(a.gun, a.saat) for a in eski}
        yeni_dilimler = {(a.gun, a.saat) for a in simdi}
        giden = len(eski_dilimler - yeni_dilimler)
        tasinan += giden
        dersler.append({
            "ders_id": d.id,
            "tur": "saat" if giden else "derslik",
            "tasinan_saat": giden,
            "eski": _sirali(eski - simdi),
            "yeni": _sirali(simdi - eski),
        })
    return {
        "saati_degisen_ders": sum(x["tur"] == "saat" for x in dersler),
        "dersligi_degisen_ders": sum(x["tur"] == "derslik" for x in dersler),
        "tasinan_saat": tasinan,
        "dersligi_degisen_saat": baska_derslikte,
        "toplam_ders": len(bolum.dersler),
        "toplam_saat": sum(d.haftalik_saat for d in bolum.dersler),
        "dersler": dersler,
    }


def _yer(atamalar: list[dict]) -> str:
    """Gün ve saat sırasındaki atamalar → "Cuma 09:00–12:00, Salı 13:00–14:00" """
    bloklar: list[list] = []
    for a in atamalar:
        if bloklar and bloklar[-1][0] == a["gun"] and bloklar[-1][2] == a["saat"]:
            bloklar[-1][2] += 1
        else:
            bloklar.append([a["gun"], a["saat"], a["saat"] + 1])
    return ", ".join(f"{gun} {bas:02d}:00–{son:02d}:00" for gun, bas, son in bloklar)


def degisim_satirlari(bolum: Bolum, degisim: dict) -> list[str]:
    """Yeri değişen her ders için "BMT301 Algoritma Analizi: Cuma 09:00–12:00 → Salı 13:00–16:00"."""
    adlar = {r.id: r.ad for r in bolum.derslikler}  # bölümden kalkmış dersliğin yalnızca kimliği bilinir
    satirlar = []
    for x in degisim["dersler"]:
        eski_yer, yeni_yer = (
            ", ".join(dict.fromkeys(adlar.get(a["derslik_id"], a["derslik_id"]) for a in x[k]))
            for k in ("eski", "yeni")
        )
        if x["tur"] == "derslik":
            fark = f"{eski_yer} → {yeni_yer} ({_yer(x['yeni'])})"
        elif not x["yeni"]:  # dersin haftalık saati azalmış
            fark = f"{_yer(x['eski'])} kalktı"
        else:
            fark = f"{_yer(x['eski'])} → {_yer(x['yeni'])}" + (f", {yeni_yer}" if eski_yer != yeni_yer else "")
        satirlar.append(f"{x['ders_id']} {bolum.ders(x['ders_id']).ad}: {fark}")
    return satirlar
