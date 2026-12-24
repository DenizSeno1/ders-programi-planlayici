"""Deney komutu: yöntemleri test setleri üzerinde ölçer, sonucu sonuclar/ altına yazar.

    python -m planlayici.degerlendirme --set gelistirme --yontem zincir   # istem ayarı burada
    python -m planlayici.degerlendirme --set yorumlama --yontem zincir    # test: yalnızca sonda
    python -m planlayici.degerlendirme --set senaryo   --yontem zincir
    python -m planlayici.degerlendirme --set senaryo   --yontem sadece_llm
    python -m planlayici.degerlendirme --set senaryo   --yontem altin      # üst sınır (LLM'siz)
    python -m planlayici.degerlendirme --set yorumlama --yontem zincir --etiket istem-v2
    python -m planlayici.degerlendirme --set senaryo   --yontem zincir --tekrar 3 --etiket faz3
    python -m planlayici.degerlendirme --set senaryo2  --yontem zincir   # ikinci bölüm (genelleme)

Setler: yorumlama, gelistirme ve senaryo ilk bölümün (veriler/ornek_bolum.json) setleridir.
yorumlama2 ve senaryo2 ikinci bölümün (veriler/ikinci_bolum.json) setleridir; istemler bu
bölümü hiç görmedi. Her set kendi bölüm verisiyle koşulur; --veri bunu değiştirir.

Yöntemler:
  zincir      LLM ajanları + CP-SAT çözücü (bu projenin yöntemi)
  sadece_llm  programı doğrudan LLM yazar (kıyas)
  altin       altın koşullar doğrudan çözücüye verilir: kusursuz yorumlamada ulaşılabilecek
              üst sınır; çözücünün ve senaryo etiketlerinin doğruluğunu da sınar

Her sonuç dosyası, tekrarlanabilirlik için "ortam" altında LLM ayarlarını (model, sıcaklık,
JSON modu, düşünme), istem sürümünü (istemler.py özeti), git commit'ini ve LLM kullanımını
(çağrı/token sayısı) kaydeder. Tablo için: python -m planlayici.degerlendirme.rapor
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from planlayici.alan import Bolum
from planlayici.degerlendirme.calistir import (
    YontemCiktisi,
    degerlendir_senaryolar,
    degerlendir_yorumlama,
    sonucu_kaydet,
)
from planlayici.kosullar import kosullari_ayristir

KOK = Path(__file__).resolve().parents[2]
SETLER = {
    "yorumlama": KOK / "deneyler" / "yorumlama_seti.jsonl",
    "gelistirme": KOK / "deneyler" / "gelistirme_seti.jsonl",
    "senaryo": KOK / "deneyler" / "senaryolar.json",
    "yorumlama2": KOK / "deneyler" / "ikinci_bolum" / "yorumlama_seti.jsonl",
    "senaryo2": KOK / "deneyler" / "ikinci_bolum" / "senaryolar.json",
}
# İstek ↔ beklenen koşul setleri (JSONL). İstemler "gelistirme" setine bakılarak ayarlanır;
# "yorumlama" test setidir, istem değişikliklerinden sonra yalnızca son ölçüm için koşulur.
# "yorumlama2" ikinci bölümün test setidir (genelleme); istem ayarında hiç kullanılmaz.
YORUMLAMA_SETLERI = ("yorumlama", "gelistirme", "yorumlama2")
VARSAYILAN_VERI = KOK / "veriler" / "ornek_bolum.json"
# Varsayılan bölüm verisinden farklı veriyle koşulan setler
SET_VERISI = {
    "yorumlama2": KOK / "veriler" / "ikinci_bolum.json",
    "senaryo2": KOK / "veriler" / "ikinci_bolum.json",
}
ISTEM_DOSYASI = KOK / "planlayici" / "ajanlar" / "istemler.py"


def _kirp(set_adi: str, sinir: int | None) -> Path:
    """--sinir verilirse setin ilk N örneğini geçici dosyaya yazar (yavaş LLM'de hızlı deneme)."""
    yol = SETLER[set_adi]
    if not sinir:
        return yol
    metin = yol.read_text(encoding="utf-8")
    if set_adi in YORUMLAMA_SETLERI:
        icerik = "\n".join([s for s in metin.splitlines() if s.strip()][:sinir])
    else:
        icerik = json.dumps(json.loads(metin)[:sinir], ensure_ascii=False)
    gecici = Path(tempfile.mkdtemp()) / yol.name
    gecici.write_text(icerik, encoding="utf-8")
    return gecici


def istem_surumu() -> str:
    """istemler.py içeriğinin kısa özeti: istem değişince değişir (commit edilmemiş olsa da)."""
    icerik = ISTEM_DOSYASI.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(icerik).hexdigest()[:10]


def _git(*arg: str) -> str | None:
    try:
        cikti = subprocess.run(
            ["git", "-C", str(KOK), *arg], capture_output=True, encoding="utf-8", errors="replace",
            timeout=10, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return cikti.stdout.strip()


def ortam_bilgisi(istemci=None) -> dict:
    degisiklik = _git("status", "--porcelain", "--untracked-files=no")
    return {
        "zaman": datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "git_commit": _git("rev-parse", "--short", "HEAD"),
        "git_degisiklik_var": bool(degisiklik) if degisiklik is not None else None,
        "istem_surumu": istem_surumu(),
        "llm": istemci.bilgi() if istemci is not None else None,
    }


def _uzlasma_metni(uzlasma) -> str | None:
    if uzlasma is None:
        return None
    if uzlasma.degisiklikler:  # çözücünün denetim sonucu her önerinin sonuna yazılır
        satirlar = [f"- {d.metin} [{d.durum}]" for d in uzlasma.degisiklikler]
    else:
        satirlar = [f"- {o}" for o in uzlasma.oneriler]
    return "\n".join([uzlasma.aciklama, *satirlar])


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m planlayici.degerlendirme")
    ap.add_argument("--set", choices=list(SETLER), required=True)
    ap.add_argument("--yontem", choices=["zincir", "sadece_llm", "altin"], required=True)
    ap.add_argument("--veri", help="bölüm verisi (varsayılan: setin kendi bölümü)")
    ap.add_argument("--sinir", type=int, help="yalnızca ilk N örnek")
    ap.add_argument("--llm-kontrol-yok", action="store_true", help="doğrulayıcının LLM öz-kontrolünü kapat")
    ap.add_argument("--zaman-siniri", type=float, default=30.0, help="çözücü süre sınırı (sn)")
    ap.add_argument("--kalite", action="store_true", help="çözücünün kalite aşamasını aç (zincir ve altın)")
    ap.add_argument("--kalite-siniri", type=float, default=15.0, help="kalite aşamasının süre sınırı (sn)")
    ap.add_argument("--etiket", help="deneyi adlandırır (ör. istem-v2); dosya adına ve kayda girer")
    ap.add_argument(
        "--tekrar", type=int, default=1, help="aynı ölçümü N kez koşar; her koşu ayrı dosyaya yazılır"
    )
    args = ap.parse_args()
    if args.set in YORUMLAMA_SETLERI and args.yontem != "zincir":
        ap.error(f"{args.set} seti yalnızca --yontem zincir ile ölçülür (sadece_llm koşul üretmez)")
    if args.tekrar < 1:
        ap.error("--tekrar en az 1 olmalı")

    if args.veri is None:  # sonuç dosyasına hangi verinin kullanıldığı yazılsın
        args.veri = str(SET_VERISI.get(args.set, VARSAYILAN_VERI))
    bolum = Bolum.yukle(args.veri)
    set_yolu = _kirp(args.set, args.sinir)
    for no in range(1, args.tekrar + 1):
        if args.tekrar > 1:
            print(f"\n=== Tekrar {no}/{args.tekrar}")
        _olc_ve_kaydet(args, bolum, set_yolu, no)


def _olc_ve_kaydet(args: argparse.Namespace, bolum: Bolum, set_yolu: Path, tekrar_no: int) -> None:
    """Bir koşu: ölçer, sonucu sonuclar/ altına yazar, özeti basar."""
    llm_kontrol = not args.llm_kontrol_yok
    istemci = None
    if args.yontem in ("zincir", "sadece_llm"):
        from planlayici.llm.istemci import komut_istemcisi

        istemci = komut_istemcisi()  # her tekrarda yeni: kullanım sayaçları koşu başına tutulur

    if args.set in YORUMLAMA_SETLERI:
        from planlayici.boru_hatti import isteklerden_kosullar

        def yorumlayici(istek):
            kosullar, yorumlar, uyarilar = isteklerden_kosullar(
                [istek], bolum, istemci, llm_kontrol=llm_kontrol
            )
            y = yorumlar[0]
            return kosullar, {"deneme_sayisi": y.deneme_sayisi, "gecerli": y.gecerli, "uyarilar": uyarilar}

        sonuc = degerlendir_yorumlama(set_yolu, yorumlayici, bolum)
    else:
        if args.yontem == "zincir":
            from planlayici.boru_hatti import planla

            def yontem(istekler):
                s = planla(
                    istekler, bolum, istemci, llm_kontrol=llm_kontrol, zaman_siniri_sn=args.zaman_siniri,
                    kalite=args.kalite, kalite_siniri_sn=args.kalite_siniri,
                )
                celisen = [s.kosullar[i] for i in s.cozum.celisen_kosullar]
                return YontemCiktisi(
                    s.cozum.program,
                    s.kosullar,
                    celisen_kosullar=celisen,
                    aciklama=_uzlasma_metni(s.uzlasma),
                    ek={"durum": s.durum, "uyarilar": s.uyarilar}
                    | ({"kalite_cezasi": s.cozum.kalite_cezasi} if args.kalite else {}),
                )

        elif args.yontem == "sadece_llm":
            from planlayici.sadece_llm.uretici import program_uret

            def yontem(istekler):
                r = program_uret(istemci, bolum, istekler)
                ek = {"cozum_yok_dedi": r.cozum_yok_dedi, "hata": r.hata}
                if r.program is None:  # başarısız ya da "çözüm yok": ham cevap analiz için saklanır
                    ek["ham_cevap"] = r.ham_cevap
                return YontemCiktisi(r.program, [], None, r.aciklama or r.hata, ek)

        else:  # altin
            from planlayici.cozucu import coz

            altinlar = {
                tuple(s["istekler"]): kosullari_ayristir(s["beklenen_kosullar"])
                for s in json.loads(set_yolu.read_text(encoding="utf-8"))
            }

            def yontem(istekler):
                kosullar = altinlar[tuple(istekler)]
                c = coz(
                    bolum, kosullar, zaman_siniri_sn=args.zaman_siniri, kalite=args.kalite,
                    kalite_siniri_sn=args.kalite_siniri,
                )
                celisen = [kosullar[i] for i in c.celisen_kosullar]
                ek = {"durum": c.durum} | ({"kalite_cezasi": c.kalite_cezasi} if args.kalite else {})
                return YontemCiktisi(c.program, kosullar, celisen_kosullar=celisen, ek=ek)

        sonuc = degerlendir_senaryolar(set_yolu, bolum, yontem)

    sonuc["ayarlar"] = {**vars(args), "tekrar_no": tekrar_no}
    sonuc["ortam"] = ortam_bilgisi(istemci)
    if istemci is not None:
        sonuc["ortam"]["llm_kullanim"] = istemci.kullanim()
    ad = f"{args.set}_{args.yontem}"
    if args.etiket:
        ad += "_" + re.sub(r"[^\w.-]+", "-", args.etiket).strip("-")
    yol = sonucu_kaydet(sonuc, ad)
    print(json.dumps(sonuc["ozet"], ensure_ascii=False, indent=2))
    if istemci is not None:
        k = istemci.kullanim()
        print(f"\nLLM: {k['cagri_sayisi']} çağrı, {k['prompt_token']} + {k['cevap_token']} token")
        if k["kesilen_cevap"]:
            print(
                f"UYARI: {k['kesilen_cevap']} cevap uzunluk sınırında kesildi. Bağlam penceresi "
                "küçük olabilir (bkz. docs/YEREL_LLM.md, 'Bağlam penceresi')."
            )
    print(f"\nAyrıntılı sonuç: {yol}")


if __name__ == "__main__":
    main()
