"""Demo: Türkçe isteklerden ders programını tek sayfalık bir HTML'e döker (sunum için).

    python -m planlayici.demo "Ahmet Hoca cuma günleri gelemiyor" "2. sınıflar mümkünse sabah olsun"
    python -m planlayici.demo --senaryo S4                    # senaryo setinden istekler (LLM ile)
    python -m planlayici.demo --senaryo ES5 --altin           # LLM'siz: senaryonun altın koşulları
    python -m planlayici.demo --kosullar veriler/ornek_kosullar.json
    python -m planlayici.demo --senaryo S7 --kiyas            # sadece LLM'in programını da göster
    python -m planlayici.demo --senaryo S7 --ac               # sayfayı tarayıcıda aç

Sayfada istekler, çıkarılan koşullar (programda sağlanıp sağlanmadığıyla), her sınıfın haftalık
programı; çözüm yoksa çelişen koşullar ve uzlaştırıcının açıklaması bulunur. Program kalitesi
aşaması (docs/PROGRAM_KALITESI.md) demoda varsayılan olarak açıktır (--kalite-yok ile kapanır).
Çıktı varsayılan olarak sonuclar/demo.html'e yazılır; ek paket gerekmez.
"""

from __future__ import annotations

import argparse
import json
import webbrowser
from datetime import datetime
from html import escape
from pathlib import Path

from planlayici.alan import GUNLER, SAATLER, Bolum, Program
from planlayici.cozucu import coz
from planlayici.cozucu_onerileri import cozucu_onerileri, oneri_cumlesi
from planlayici.degerlendirme.denetleyici import denetle
from planlayici.girdi import bolum_oku, kosullari_oku
from planlayici.kosullar import (
    AyniGunOlmasin,
    BosGun,
    DersBlok,
    DersDerslik,
    GunlukMaxSaat,
    ZamanYasak,
    ZamanZorunlu,
    kosullari_ayristir,
)

KOK = Path(__file__).resolve().parents[1]
SENARYO_SETLERI = (
    (KOK / "deneyler" / "senaryolar.json", KOK / "veriler" / "ornek_bolum.json"),
    (KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json", KOK / "veriler" / "ikinci_bolum.json"),
)
VARSAYILAN_VERI = KOK / "veriler" / "ornek_bolum.json"
VARSAYILAN_CIKTI = KOK / "sonuclar" / "demo.html"


# --- Koşulların Türkçe açıklaması --------------------------------------------------------------


def _hedef(bolum: Bolum, hedef_turu: str, hedef_id: str) -> str:
    try:
        if hedef_turu == "hoca":
            return f"{bolum.hoca(hedef_id).ad} ({hedef_id})"
        if hedef_turu == "grup":
            return f"{bolum.grup(hedef_id).ad} ({hedef_id})"
        return f"{bolum.ders(hedef_id).ad} ({hedef_id})"
    except KeyError:
        return f"bilinmeyen {hedef_turu} {hedef_id}"


def _ders(bolum: Bolum, ders_id: str) -> str:
    return _hedef(bolum, "ders", ders_id)


def _saatler(saatler: list[int]) -> str:
    s = sorted(set(saatler))
    if s == list(range(s[0], s[-1] + 1)):
        return f"{s[0]:02d}:00–{s[-1] + 1:02d}:00 arası"
    return ", ".join(f"{x:02d}:00" for x in s) + " saatleri"


def _gunler(gunler: list[str]) -> str:
    return ", ".join(g for g in GUNLER if g in set(gunler))


def kosul_aciklamasi(kosul, bolum: Bolum) -> str:
    """Koşulun okunur Türkçe karşılığı (ör. "Prof. Dr. ... (H1): Cuma, bütün gün ders olmasın")."""
    if isinstance(kosul, (ZamanYasak, ZamanZorunlu)):
        gun = None if kosul.gunler is None else _gunler(kosul.gunler)
        saat = None if kosul.saatler is None else _saatler(kosul.saatler)
        hedef = _hedef(bolum, kosul.hedef_turu, kosul.hedef_id)
        if isinstance(kosul, ZamanYasak):
            zaman = ", ".join(x for x in (gun or "her gün", saat or ("bütün gün" if gun else None)) if x)
            return f"{hedef}: {zaman} ders olmasın"
        zaman = ", ".join(x for x in (gun and f"{gun} günleri", saat) if x) or "her zaman"
        return f"{hedef}: dersler yalnızca {zaman}"
    if isinstance(kosul, DersBlok):
        return f"{_ders(bolum, kosul.ders_id)}: {kosul.blok_uzunlugu} saatlik bloklar halinde"
    if isinstance(kosul, DersDerslik):
        try:
            derslik = f"{bolum.derslik(kosul.derslik_id).ad} ({kosul.derslik_id})"
        except KeyError:
            derslik = f"bilinmeyen derslik {kosul.derslik_id}"
        return f"{_ders(bolum, kosul.ders_id)}: {derslik} dersliğinde"
    if isinstance(kosul, GunlukMaxSaat):
        return f"{_hedef(bolum, kosul.hedef_turu, kosul.hedef_id)}: günde en çok {kosul.max_saat} saat"
    if isinstance(kosul, BosGun):
        return f"{_hedef(bolum, kosul.hedef_turu, kosul.hedef_id)}: haftada en az bir gün hiç ders olmasın"
    if isinstance(kosul, AyniGunOlmasin):
        return ", ".join(_ders(bolum, d) for d in kosul.ders_idler) + ": aynı gün olmasın"
    return kosul.tip  # pragma: no cover


# --- HTML ----------------------------------------------------------------------------------

_CSS = """
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 2rem auto; max-width: 1100px;
       color: #1f2328; line-height: 1.45; padding: 0 1rem; }
h1 { font-size: 1.5rem; margin-bottom: .2rem; } h2 { font-size: 1.15rem; margin-top: 2rem; }
.alt { color: #59636e; font-size: .9rem; }
table { border-collapse: collapse; width: 100%; margin: .5rem 0 1rem; font-size: .9rem; }
th, td { border: 1px solid #d1d9e0; padding: .35rem .5rem; vertical-align: top; text-align: left; }
th { background: #f6f8fa; }
.program td { height: 3.2rem; width: 18%; } .program td.saat { width: 7%; color: #59636e; white-space: nowrap; }
.ders { border-radius: 4px; padding: .2rem .35rem; font-size: .82rem; }
.ders b { display: block; font-size: .85rem; }
.durum { padding: .7rem 1rem; border-radius: 6px; margin: 1rem 0; font-weight: 600; }
.ok { background: #dafbe1; border: 1px solid #4ac26b; } .yok { background: #ffebe9; border: 1px solid #ff8182; }
.uyari { background: #fff8c5; border: 1px solid #d4a72c; }
.evet { color: #1a7f37; font-weight: 700; } .hayir { color: #cf222e; font-weight: 700; }
.celisen { background: #ffebe9; }
code { font-size: .85em; }
.rozet { display: inline-block; border-radius: 999px; padding: 0 .45rem; font-size: .8rem; font-weight: 600;
         background: #eaeef2; margin-right: .3rem; }
.rozet.cozuyor { background: #dafbe1; color: #116329; } .rozet.cozmuyor { background: #ffebe9; color: #a40e26; }
"""

# Uzlaşma önerisinin çözücüyle denenmesinin sonucu (planlayici/oneri_denetimi.py)
_ONERI_ROZETI = {
    "cozuyor": "✓ çözüyor",
    "cozmuyor": "✗ çözmüyor",
    "belirsiz": "? karar verilemedi",
    "gecersiz": "geçersiz öneri",
    "denetlenemez": "denenemedi",
    "denenmedi": "denenmedi",
}


def _oneri_maddesi(d) -> str:
    rozet = _ONERI_ROZETI.get(d.durum, d.durum)
    bilgi = d.neden and (d.durum != "cozuyor" or d.eylem == "tercihe_cevir")  # tercih de sağlanamaz notu
    neden = f" <span class='alt'>{escape(d.neden)}</span>" if bilgi else ""
    return f"<li><span class='rozet {escape(d.durum)}'>{escape(rozet)}</span>{escape(d.metin)}{neden}</li>"


def _renk(i: int, toplam: int) -> str:
    return f"hsl({round(360 * i / max(toplam, 1))}, 70%, 88%)"


def _program_tablosu(bolum: Bolum, program: Program, grup_id: str, renkler: dict[str, str]) -> str:
    dersler = {d.id: d for d in bolum.grup_dersleri(grup_id)}
    hucre: dict[tuple[str, int], list] = {}
    for a in program.atamalar:
        if a.ders_id in dersler:
            hucre.setdefault((a.gun, a.saat), []).append(a)
    satirlar = ["<table class='program'><tr><th></th>" + "".join(f"<th>{g}</th>" for g in GUNLER) + "</tr>"]
    for s in SAATLER:
        hucreler = []
        for g in GUNLER:
            icerik = []
            for a in hucre.get((g, s), []):
                d = dersler[a.ders_id]
                try:
                    derslik = bolum.derslik(a.derslik_id).ad
                except KeyError:
                    derslik = a.derslik_id
                try:
                    hoca = bolum.hoca(d.hoca_id).ad
                except KeyError:
                    hoca = d.hoca_id
                icerik.append(
                    f"<div class='ders' style='background:{renkler.get(d.id, '#eee')}'>"
                    f"<b>{escape(d.ad)}</b>{escape(d.id)} · {escape(derslik)}<br>{escape(hoca)}</div>"
                )
            hucreler.append("<td>" + "".join(icerik) + "</td>")
        satirlar.append(f"<tr><td class='saat'>{s:02d}:00–{s + 1:02d}:00</td>" + "".join(hucreler) + "</tr>")
    satirlar.append("</table>")
    return "\n".join(satirlar)


def _kosul_tablosu(bolum: Bolum, kosullar: list, saglanan: list[bool] | None, celisen: set[int]) -> str:
    if not kosullar:
        return "<p class='alt'>Koşul yok.</p>"
    kaynakli = any(k.kaynak_metin for k in kosullar)
    satirlar = [
        "<table><tr><th>#</th><th>Tür</th><th>Koşul</th>"
        + ("<th>İstekteki ifade</th>" if kaynakli else "")
        + ("<th>Programda</th>" if saglanan is not None else "")
        + "</tr>"
    ]
    for i, k in enumerate(kosullar):
        tur = "zorunlu" if k.zorunlu else f"tercih (ağırlık {k.agirlik})"
        if saglanan is None:
            durum = ""
        else:
            durum = "<span class='evet'>✓ sağlandı</span>" if saglanan[i] else "<span class='hayir'>✗ sağlanmadı</span>"
            durum = f"<td>{durum}</td>"
        sinif = " class='celisen'" if i in celisen else ""
        satirlar.append(
            f"<tr{sinif}><td>{i}</td><td>{tur}</td><td>{escape(kosul_aciklamasi(k, bolum))}</td>"
            + (f"<td>{escape(k.kaynak_metin or '–')}</td>" if kaynakli else "")
            + f"{durum}</tr>"
        )
    satirlar.append("</table>")
    return "\n".join(satirlar)


def sayfa(
    bolum: Bolum,
    istekler: list[str],
    kosullar: list,
    cozum,
    kip: str,
    uyarilar: list[str] | None = None,
    uzlasma=None,
    kiyas=None,
    uzlasma_notu: str = "",
    gevsetmeler=None,
) -> str:
    """Demo sayfasının HTML'i. `uzlasma`: uzlaştırıcının önerisi (yalnızca çözüm yoksa);
    `kiyas`: sadece LLM sonucu (SadeceLLMSonucu) ya da None; `gevsetmeler`: çelişen koşullar için
    çözücünün önerileri (planlayici/cozucu_onerileri.py)."""
    renkler = {d.id: _renk(i, len(bolum.dersler)) for i, d in enumerate(bolum.dersler)}
    parcalar = [
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>Ders programı: {escape(bolum.ad)}</title><style>{_CSS}</style></head><body>",
        "<h1>Ders Programı Planlayıcı</h1>",
        f"<p class='alt'>{escape(bolum.ad)} · {len(bolum.dersler)} ders, "
        f"{sum(d.haftalik_saat for d in bolum.dersler)} ders saati, {len(bolum.gruplar)} sınıf · "
        f"{escape(kip)} · {datetime.now():%d.%m.%Y %H:%M}</p>",
    ]
    if istekler:
        parcalar += ["<h2>İstekler</h2><ol>", *(f"<li>{escape(i)}</li>" for i in istekler), "</ol>"]

    saglanan = None
    if cozum.program is not None:
        saglanan = denetle(bolum, cozum.program, kosullar).kosul_sonuclari
    celisen = set(cozum.celisen_kosullar)
    parcalar += ["<h2>Çıkarılan koşullar</h2>", _kosul_tablosu(bolum, kosullar, saglanan, celisen)]
    for u in uyarilar or []:
        parcalar.append(f"<div class='durum uyari'>{escape(u)}</div>")

    if cozum.program is not None:
        rapor = denetle(bolum, cozum.program, kosullar)
        ek = f" · kalite cezası {cozum.kalite_cezasi}" if cozum.kalite_cezasi is not None else ""
        tercih = (
            f"sağlanamayan tercih: {len(cozum.saglanmayan_tercihler)}" if cozum.saglanmayan_tercihler
            else "bütün tercihler sağlandı" if any(not k.zorunlu for k in kosullar) else "tercih yok"
        )
        parcalar.append(
            f"<div class='durum ok'>Program bulundu ({cozum.sure_sn:.1f} sn) · temel kurallar: "
            f"{'uyuyor' if rapor.gecerli else 'İHLAL VAR'} · {tercih}{ek}</div>"
        )
        for g in bolum.gruplar:
            parcalar += [f"<h2>{escape(g.ad)} ({g.id}, {g.ogrenci_sayisi} öğrenci)</h2>",
                         _program_tablosu(bolum, cozum.program, g.id, renkler)]
    else:
        baslik = "Çözüm yok" if cozum.durum == "cozumsuz" else f"Çözüm bulunamadı ({cozum.durum})"
        parcalar.append(f"<div class='durum yok'>{baslik} ({cozum.sure_sn:.1f} sn)</div>")
        if cozum.temel_kurallar_cozumsuz:
            parcalar.append("<p>Koşullar olmadan da çözüm yok: bölüm verisi (kapasite, saatler) gözden geçirilmeli.</p>")
        elif celisen:
            parcalar.append(
                "<p>Birlikte sağlanamayan zorunlu koşullar (tabloda kırmızı): "
                + ", ".join(f"#{i}" for i in sorted(celisen))
                + ". Bu küme en küçüktür: herhangi biri kaldırılırsa kalanlar birlikte sağlanabilir.</p>"
            )
        if gevsetmeler:
            parcalar += [
                "<h2>En küçük gevşetmeler</h2>",
                "<p class='alt'>Çözücü buldu (LLM değil): her koşul için, öbürleri aynen kalırken çelişkiyi "
                "gideren en küçük değişiklik. Birini uygulamak yeter.</p>",
                "<ul>",
                *(f"<li>#{o.kosul}: {escape(oneri_cumlesi(o))}</li>" for o in gevsetmeler),
                "</ul>",
            ]
        if uzlasma is not None:
            degisiklikler = getattr(uzlasma, "degisiklikler", None) or []
            denendi = [d for d in degisiklikler if d.durum in ("cozuyor", "cozmuyor", "belirsiz")]
            parcalar += [
                "<h2>Uzlaştırıcının açıklaması</h2>",
                *([f"<p class='alt'>{escape(uzlasma_notu)}</p>"] if uzlasma_notu else []),
                f"<p>{escape(uzlasma.aciklama)}</p>",
                *(
                    [f"<p class='alt'>Çözücü her öneriyi denedi: {len(degisiklikler)} öneriden "
                     f"{sum(d.durum == 'cozuyor' for d in degisiklikler)} tanesi programı kuruyor.</p>"]
                    if denendi else []
                ),
                "<ul>",
                *(
                    (_oneri_maddesi(d) for d in degisiklikler)
                    if degisiklikler
                    else (f"<li>{escape(o)}</li>" for o in uzlasma.oneriler)
                ),
                "</ul>",
            ]

    if kiyas is not None:
        parcalar.append("<h2>Kıyas: programı yalnızca LLM yazarsa</h2>")
        if kiyas.program is None:
            neden = "“çözüm yok” dedi" if kiyas.cozum_yok_dedi else f"program vermedi ({escape(kiyas.hata or '')})"
            parcalar.append(f"<p>Sadece LLM {neden}. {escape(kiyas.aciklama or '')}</p>")
        else:
            r = denetle(bolum, kiyas.program, kosullar)
            parcalar.append(
                f"<div class='durum {'ok' if r.gecerli else 'yok'}'>Sadece LLM: {len(kiyas.program.atamalar)} atama "
                f"({sum(d.haftalik_saat for d in bolum.dersler)} ders saati gerekiyordu) · "
                f"{len(r.temel_ihlaller)} temel kural ihlali</div>"
            )
            if r.temel_ihlaller:
                parcalar += ["<ul>", *(f"<li>{escape(m)}</li>" for m in r.temel_ihlaller[:12]), "</ul>"]
                if len(r.temel_ihlaller) > 12:
                    parcalar.append(f"<p class='alt'>... ve {len(r.temel_ihlaller) - 12} ihlal daha.</p>")

    parcalar += [
        "<p class='alt'>Kişiler ve bölümler kurgusaldır. Koşulları LLM ajanları çıkarır, programı OR-Tools CP-SAT "
        "çözücüsü kurar; temel kurallar (çakışma, kapasite, ders saati) çözücü tarafından garanti edilir.</p>",
        "</body></html>",
    ]
    return "\n".join(parcalar)


# --- Komut satırı -------------------------------------------------------------------------------


def senaryo_bul(kimlik: str) -> tuple[dict, Path]:
    """Senaryo setlerinde kimliği arar; (senaryo, bölüm verisi) döner."""
    olanlar = []
    for set_yolu, veri in SENARYO_SETLERI:
        for s in json.loads(set_yolu.read_text(encoding="utf-8")):
            if s["id"] == kimlik.upper():
                return s, veri
            olanlar.append(s["id"])
    raise KeyError(f"Senaryo bulunamadı: {kimlik} (olanlar: {', '.join(olanlar)})")


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(prog="python -m planlayici.demo", description=__doc__.splitlines()[0])
    ap.add_argument("istekler", nargs="*", help="Türkçe istekler (her biri ayrı tırnak içinde)")
    ap.add_argument("--senaryo", help="istekleri senaryo setinden al (ör. S4, ES5)")
    ap.add_argument("--altin", action="store_true", help="LLM'siz: senaryonun altın koşullarını kullan")
    ap.add_argument("--kosullar", help="LLM'siz: koşulları bu JSON dosyasından al")
    ap.add_argument("--veri", help="bölüm verisi (varsayılan: senaryonun bölümü ya da örnek bölüm)")
    ap.add_argument("--kiyas", action="store_true", help="sadece LLM'in programını da üret ve göster")
    ap.add_argument("--llm-kontrol-yok", action="store_true", help="doğrulayıcının LLM öz-kontrolünü kapat")
    ap.add_argument("--kalite-yok", action="store_true", help="program kalitesi aşamasını kapat")
    ap.add_argument("--cikti", default=str(VARSAYILAN_CIKTI), help="HTML dosyası")
    ap.add_argument("--ac", action="store_true", help="sayfayı tarayıcıda aç")
    args = ap.parse_args(argv)

    istekler, veri, altin = list(args.istekler), args.veri, None
    if args.senaryo:
        try:
            senaryo, senaryo_verisi = senaryo_bul(args.senaryo)
        except KeyError as e:
            ap.error(e.args[0])
        istekler = istekler or senaryo["istekler"]
        veri = veri or senaryo_verisi
        altin = kosullari_ayristir(senaryo["beklenen_kosullar"])
    if args.altin and altin is None:
        ap.error("--altin yalnızca --senaryo ile kullanılır")
    if not (istekler or args.kosullar):
        ap.error("istek, --senaryo ya da --kosullar verin")
    bolum = bolum_oku(veri or VARSAYILAN_VERI)
    kalite = not args.kalite_yok

    istemci = None
    uyarilar: list[str] = []
    uzlasma, uzlasma_notu = None, ""
    if args.kosullar or args.altin:
        if args.kosullar:
            kosullar = kosullari_oku(args.kosullar, bolum)
            kip = f"LLM'siz: koşullar {Path(args.kosullar).name} dosyasından"
            if not istekler:
                istekler = [k.kaynak_metin for k in kosullar if k.kaynak_metin]
        else:
            kosullar = altin
            kip = f"LLM'siz: {args.senaryo} senaryosunun altın koşulları"
        cozum = coz(bolum, kosullar, kalite=kalite, zorunlu_ipucu=True)
        if cozum.durum == "cozumsuz":
            from planlayici.ajanlar.uzlastirici import Uzlastirici

            # Altın koşulların kaynak metni boş: yedek açıklamada koşulun Türkçesi görünsün
            celisenler = [
                k if k.kaynak_metin else k.model_copy(update={"kaynak_metin": kosul_aciklamasi(k, bolum)})
                for k in (kosullar[i] for i in cozum.celisen_kosullar)
            ]
            uzlasma = Uzlastirici._yedek(celisenler, cozum.temel_kurallar_cozumsuz)
            uzlasma_notu = "LLM'siz kip: uzlaştırıcının LLM kullanmayan, kural tabanlı yedek açıklaması."
    else:
        from planlayici.boru_hatti import planla
        from planlayici.llm.istemci import LLMBaglantiHatasi, komut_istemcisi

        istemci = komut_istemcisi()
        try:
            sonuc = planla(
                istekler, bolum, istemci, llm_kontrol=not args.llm_kontrol_yok, kalite=kalite,
                zorunlu_ipucu=True,
            )
        except LLMBaglantiHatasi as e:
            raise SystemExit(f"HATA: {e}") from None
        kosullar, cozum, uzlasma, uyarilar = sonuc.kosullar, sonuc.cozum, sonuc.uzlasma, sonuc.uyarilar
        bilgi = istemci.bilgi()
        kip = f"LLM: {bilgi.get('model') or bilgi.get('saglayici')}"
    kip += f" · kalite aşaması {'açık' if kalite else 'kapalı'}"

    gevsetmeler = None
    if cozum.durum == "cozumsuz":
        gevsetmeler = cozucu_onerileri(bolum, kosullar, cozum.celisen_kosullar)

    kiyas = None
    if args.kiyas:
        from planlayici.llm.istemci import komut_istemcisi
        from planlayici.sadece_llm.uretici import program_uret

        kiyas = program_uret(istemci or komut_istemcisi(), bolum, istekler)

    yol = Path(args.cikti)
    yol.parent.mkdir(parents=True, exist_ok=True)
    html = sayfa(bolum, istekler, kosullar, cozum, kip, uyarilar, uzlasma, kiyas, uzlasma_notu, gevsetmeler)
    yol.write_text(html, encoding="utf-8")
    print(f"Durum: {cozum.durum} · {len(kosullar)} koşul · sayfa: {yol}")
    if args.ac:
        webbrowser.open(yol.resolve().as_uri())
    return yol


if __name__ == "__main__":
    main()
