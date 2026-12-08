"""Belirsizlik tabloları: Wilson %95 aralıkları ve kesin McNemar testleri (docs/BELIRSIZLIK.md).

    python -m planlayici.degerlendirme.rapor --guven --etiket faz3,faz4
    python -m planlayici.degerlendirme.rapor --uzlasma --etiket uzlasma-v1

Yeni ölçüm yapılmaz; kayıtlı sonuç dosyalarından hesaplanır. Birim istek ya da senaryodur: oran
bütün koşuların ortalamasıdır (tekrarlı tablodaki ortalamayla aynı), aralık ise n = farklı birim
sayısıyla kurulur. Kıyaslar birim bazında çoğunluk sonucuyla (3 tekrarın en az 2'si) yapılır.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import combinations

from planlayici.degerlendirme.istatistik import aralik_metni, cogunluk, mcnemar_p, p_metni
from planlayici.degerlendirme.rapor import (
    BOLUM_SETLERI,
    _cozum_yok_dedi,
    _etiket_uyar,
    _llm,
    _llm_kosulari,
    _sutun_kosulari,
)

Cikarici = Callable[[dict], dict[str, bool]]


# --- Birim başarıları: bir koşudan {birim kimliği: başarılı mı} --------------------------------


def yorumlama_tam(s: dict) -> dict[str, bool]:
    return {o["id"]: bool((o.get("karsilastirma") or {}).get("tam_eslesme")) for o in s.get("ornekler", [])}


def tam_uyumlu(s: dict) -> dict[str, bool]:
    return {x["id"]: bool(x["tam_uyumlu"]) for x in s.get("senaryolar", []) if x["cozulebilir"]}


def celiski_dogru(s: dict) -> dict[str, bool]:
    return {
        x["id"]: bool(x["celiski"]["dogru"])
        for x in s.get("senaryolar", [])
        if not x["cozulebilir"] and x.get("celiski") is not None
    }


def cozum_yok(s: dict) -> dict[str, bool]:
    return {x["id"]: _cozum_yok_dedi(x) for x in s.get("senaryolar", []) if not x["cozulebilir"]}


def birim_basarilari(kosular: list[dict], cikar: Cikarici) -> dict[str, list[bool]]:
    """Her birimin koşulardaki başarıları, koşu sırasıyla."""
    birimler: dict[str, list[bool]] = {}
    for s in kosular:
        for kimlik, basari in cikar(s).items():
            birimler.setdefault(kimlik, []).append(basari)
    return birimler


def oran_ve_n(birimler: dict[str, list[bool]]) -> tuple[float, int] | None:
    """Bütün koşuların ortalama başarısı ve farklı birim sayısı."""
    hepsi = [b for liste in birimler.values() for b in liste]
    if not hepsi:
        return None
    return sum(hepsi) / len(hepsi), len(birimler)


def _hucre(birimler: dict[str, list[bool]]) -> str:
    sonuc = oran_ve_n(birimler)
    return "–" if sonuc is None else aralik_metni(*sonuc)


def kiyas(a: dict[str, list[bool]], b: dict[str, list[bool]]) -> tuple[int, int, int, float]:
    """Ortak birimlerde çoğunluk sonucuyla McNemar: (birim sayısı, yalnız A, yalnız B, p)."""
    ortak = sorted(set(a) & set(b))
    ca = {k: cogunluk(a[k]) for k in ortak}
    cb = {k: cogunluk(b[k]) for k in ortak}
    yalniz_a = sum(1 for k in ortak if ca[k] and not cb[k])
    yalniz_b = sum(1 for k in ortak if cb[k] and not ca[k])
    return len(ortak), yalniz_a, yalniz_b, mcnemar_p(yalniz_a, yalniz_b)


# --- Ana deney: oran [Wilson %95] ------------------------------------------------------------

# (başlık, rol, yöntem, öz-kontrol kapalı mı [None: bakılmaz], çıkarıcı, birim adı)
GUVEN_SATIRLARI = (
    ("Yorumlama tam eşleşme, öz-kontrol kapalı", "yorumlama", "zincir", True, yorumlama_tam, "istek"),
    ("Yorumlama tam eşleşme, öz-kontrol açık", "yorumlama", "zincir", False, yorumlama_tam, "istek"),
    ("Tam uyumlu program, zincir öz-kontrol kapalı", "senaryo", "zincir", True, tam_uyumlu, "senaryo"),
    ("Tam uyumlu program, zincir öz-kontrol açık", "senaryo", "zincir", False, tam_uyumlu, "senaryo"),
    ("Tam uyumlu program, sadece LLM", "senaryo", "sadece_llm", None, tam_uyumlu, "senaryo"),
    ("Doğru çelişki kümesi, zincir öz-kontrol kapalı", "senaryo", "zincir", True, celiski_dogru, "senaryo"),
    ("Doğru çelişki kümesi, zincir öz-kontrol açık", "senaryo", "zincir", False, celiski_dogru, "senaryo"),
    ('Çözülemezde "çözüm yok" deme, sadece LLM', "senaryo", "sadece_llm", None, cozum_yok, "senaryo"),
)


def _modeller(sonuclar: list[dict], etiket: str | None, bolum: int) -> tuple[list[dict], list[str]]:
    kosular = _llm_kosulari(sonuclar, etiket, bolum)
    return kosular, sorted({_llm(s)["model"] for s in kosular})


def guven_tablosu(sonuclar: list[dict], etiket: str | None = None, bolum: int = 1) -> str:
    """Satır ölçüt, sütun model; hücre: bütün koşuların ortalaması [Wilson %95, n = birim]."""
    setler = BOLUM_SETLERI[bolum]
    kosular, modeller = _modeller(sonuclar, etiket, bolum)
    if not modeller:
        return "Henüz sonuç yok."
    satirlar = ["| Ölçüt (n) | " + " | ".join(modeller) + " |", "|---|" + "---|" * len(modeller)]
    for baslik, rol, yontem, kontrol_yok, cikar, birim in GUVEN_SATIRLARI:
        hucreler, nler = [], set()
        for m in modeller:
            b = birim_basarilari(_sutun_kosulari(kosular, setler[rol], yontem, kontrol_yok, m), cikar)
            hucreler.append(_hucre(b))
            if b:
                nler.add(len(b))
        n = "/".join(str(x) for x in sorted(nler)) or "–"
        satirlar.append(f"| {baslik} (n = {n} {birim}) | " + " | ".join(hucreler) + " |")
    return "\n".join(satirlar)


def kiyas_tablosu(sonuclar: list[dict], etiket: str | None = None, bolum: int = 1) -> str:
    """Kesin McNemar testleri: aynı modelde zincir ve sadece LLM; aynı yöntemde model çiftleri."""
    setler = BOLUM_SETLERI[bolum]
    kosular, modeller = _modeller(sonuclar, etiket, bolum)
    if not modeller:
        return "Henüz sonuç yok."

    def b(rol, yontem, kontrol_yok, model, cikar):
        return birim_basarilari(_sutun_kosulari(kosular, setler[rol], yontem, kontrol_yok, model), cikar)

    satirlar = [
        "| Kıyas | Ölçüt | n | Yalnız A | Yalnız B | p (iki yönlü) |",
        "|---|---|---|---|---|---|",
    ]
    testler, senaryo_n = 0, 0
    for m in modeller:
        for olcut, rol, cikar in (
            ("Tam uyumlu program", "senaryo", tam_uyumlu),
            ('Çözülemezde "çözüm yok" deme', "senaryo", cozum_yok),
        ):
            zincir = b(rol, "zincir", True, m, cikar)
            sadece = b(rol, "sadece_llm", None, m, cikar)
            if zincir and sadece:
                n, ya, yb, p = kiyas(zincir, sadece)
                testler += 1
                senaryo_n = max(senaryo_n, n)
                satirlar.append(
                    f"| {m}: A zincir (öz-kontrol kapalı), B sadece LLM | {olcut} | {n} | {ya} | {yb} | {p_metni(p)} |"
                )
    for m1, m2 in combinations(modeller, 2):
        a, c = b("yorumlama", "zincir", True, m1, yorumlama_tam), b("yorumlama", "zincir", True, m2, yorumlama_tam)
        if a and c:
            n, ya, yb, p = kiyas(a, c)
            testler += 1
            satirlar.append(
                f"| A {m1}, B {m2} (zincir, öz-kontrol kapalı) | Yorumlama tam eşleşme | {n} | {ya} | {yb} | {p_metni(p)} |"
            )
    if testler:
        satirlar += [
            "",
            f"{testler} test; birim bazında çoğunluk sonucu (tekrarların yarısından fazlası). Çoklu kıyas "
            f"düzeltmesi uygulanmadı; Bonferroni eşiği 0.05/{testler} = {0.05 / testler:.4f}. n senaryoda "
            f"ulaşılabilecek en küçük p 2/2^n'dir ({senaryo_n} senaryoda {2 / 2**senaryo_n:.3f}): büyük p "
            "burada 'fark yok' kanıtı değil, ölçümün gücünün düşük olduğunun göstergesidir.",
        ]
    return "\n".join(satirlar)


# --- Uzlaşma önerileri (docs/UZLASMA_DENETIMI.md) ----------------------------------------------


def degistirerek_cozen(s: dict) -> dict[str, bool]:
    """Koşuda en az bir degistir önerisi çözdü mü? (Yedeğe düşen koşuda öneri yok: hayır.)"""
    return {
        k["id"]: any(o["durum"] == "cozuyor" and o["eylem"] == "degistir" for o in k.get("oneriler", []))
        for k in s.get("senaryolar", [])
    }


def herhangi_cozen(s: dict) -> dict[str, bool]:
    return {k["id"]: any(o["durum"] == "cozuyor" for o in k.get("oneriler", [])) for k in s.get("senaryolar", [])}


def uzlasma_kosulari(sonuclar: list[dict], etiket: str | None = None, set_adi: str = "uzlasma-test") -> dict:
    """Model → o modelin uzlaşma koşuları (dosya başına bir tekrar)."""
    modeller: dict[str, list[dict]] = {}
    for s in sonuclar:
        if s["ayarlar"].get("set") == set_adi and _etiket_uyar(s, etiket) and _llm(s).get("model"):
            modeller.setdefault(_llm(s)["model"], []).append(s)
    return dict(sorted(modeller.items()))


def uzlasma_tablosu(sonuclar: list[dict], etiket: str | None = None, set_adi: str = "uzlasma-test") -> str:
    modeller = uzlasma_kosulari(sonuclar, etiket, set_adi)
    if not modeller:
        return "Henüz uzlaşma sonucu yok."

    def topla(ks: list[dict], alan: Callable[[dict], int]) -> int:
        return sum(alan(s["ozet"]) for s in ks)

    def oneriler(ks: list[dict]) -> list[dict]:
        return [o for s in ks for k in s.get("senaryolar", []) for o in k.get("oneriler", [])]

    def eylem(ks: list[dict], e: str) -> str:
        os_ = [o for o in oneriler(ks) if o["eylem"] == e]
        return f"{sum(o['durum'] == 'cozuyor' for o in os_)}/{len(os_)}" if os_ else "–"

    def kesir(pay: int, payda: int) -> str:
        return f"{pay}/{payda} ({pay / payda:.2f})" if payda else "–"

    satirlar = ["| Ölçüt | " + " | ".join(modeller) + " |", "|---|" + "---|" * len(modeller)]

    def satir(baslik: str, hucreler: list[str]) -> None:
        satirlar.append(f"| {baslik} | " + " | ".join(hucreler) + " |")

    ks = list(modeller.values())
    senaryo_n = sorted({len(birim_basarilari(k, degistirerek_cozen)) for k in ks})
    n = "/".join(map(str, senaryo_n))
    satir("Koşu (senaryo × tekrar)", [str(topla(k, lambda o: o["kosu_sayisi"])) for k in ks])
    satir(f"**Değiştirerek çözen koşu** [Wilson %95, n = {n} senaryo]",
          [_hucre(birim_basarilari(k, degistirerek_cozen)) for k in ks])
    satir(f"Herhangi bir önerisi çözen koşu [n = {n}]", [_hucre(birim_basarilari(k, herhangi_cozen)) for k in ks])
    satir("Çözen öneri / öneri",
          [kesir(sum(o["durum"] == "cozuyor" for o in oneriler(k)), len(oneriler(k))) for k in ks])
    satir("Geçerli yapı / öneri",
          [kesir(sum(o["durum"] not in ("gecersiz", "denetlenemez") for o in oneriler(k)), len(oneriler(k)))
           for k in ks])
    for e, ad in (("degistir", "değiştir"), ("tercihe_cevir", "tercihe çevir"), ("kapat", "kapat")):
        satir(f"Eylem: {ad} (çözen / önerilen)", [eylem(k, e) for k in ks])
    satir("Belirsiz öneri (çözücü süre sınırında)",
          [str(sum(o["durum"] == "belirsiz" for o in oneriler(k))) for k in ks])
    satir("Yedeğe düşen koşu", [str(topla(k, lambda o: o["yedege_dusen"])) for k in ks])
    sureler = []
    for k in ks:
        d = [x.get("llm_sure_sn") for s in k for x in s.get("senaryolar", []) if x.get("llm_sure_sn") is not None]
        sureler.append(f"{sum(d) / len(d):.1f}" if d else "–")
    satir("Ortalama LLM süresi (sn / koşu)", sureler)

    satirlar += ["", "Senaryo bazında (değiştirerek çözen tekrar / tekrar · herhangi bir önerisi çözen):", ""]
    kimlikler = sorted({i for k in ks for i in birim_basarilari(k, degistirerek_cozen)})
    satirlar += ["| Senaryo | " + " | ".join(modeller) + " |", "|---|" + "---|" * len(modeller)]
    for i in kimlikler:
        hucreler = []
        for k in ks:
            d, h = birim_basarilari(k, degistirerek_cozen).get(i, []), birim_basarilari(k, herhangi_cozen).get(i, [])
            hucreler.append(f"{sum(d)}/{len(d)} · {sum(h)}/{len(h)}" if d else "–")
        satirlar.append(f"| {i} | " + " | ".join(hucreler) + " |")

    if len(modeller) > 1:
        satirlar += ["", "Model çiftleri, değiştirerek çözen senaryo (çoğunluk; kesin McNemar, keşif amaçlı):", "",
                     "| A | B | n | Yalnız A | Yalnız B | p |", "|---|---|---|---|---|---|"]
        for (m1, k1), (m2, k2) in combinations(modeller.items(), 2):
            n_, ya, yb, p = kiyas(birim_basarilari(k1, degistirerek_cozen), birim_basarilari(k2, degistirerek_cozen))
            satirlar.append(f"| {m1} | {m2} | {n_} | {ya} | {yb} | {p_metni(p)} |")

    istem = sorted({(s.get("ortam") or {}).get("istem_surumu") or "?" for k in ks for s in k})
    commit = sorted({(s.get("ortam") or {}).get("git_commit") or "?" for k in ks for s in k})
    satirlar += ["", f"İstem {', '.join(istem)}; commit {', '.join(commit)}."]
    if any((s.get("ortam") or {}).get("git_degisiklik_var") for k in ks for s in k):
        satirlar.append("UYARI: commit edilmemiş değişiklikle koşulan dosya var.")
    if len(istem) > 1:
        satirlar.append("UYARI: koşular farklı istem sürümlerinden geliyor; --etiket ile süzün.")
    return "\n".join(satirlar)
