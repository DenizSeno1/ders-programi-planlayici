"""Panel işlerinde LLM çağrılarının izi: hangi ajan ne sordu, ne cevap aldı, ne kadar sürdü?

`IzleyenIstemci` gerçek istemciyi (canlı, kaydeden ya da kayıttan oynatan) sarar. Soruyu da cevabı da
değiştirmez; yalnızca her çağrıyı işin kaydına yazar. Panel "Ajan kaydı" sekmesini bundan çizer.
Durdurma da buradan geçer: kullanıcı işi durdurursa süren çağrı biter, sıradaki çağrı yapılmaz.
"""

from __future__ import annotations

from collections import Counter

from planlayici.ajanlar.yardimci import json_ayikla
from planlayici.llm.istemci import LLMIstemci

# Çağrının hangi ajandan geldiği istediği cevabın şemasından anlaşılır: (şemadaki alan, ajan)
_AJAN_ALANI = (
    ("kosullar", "ayristirici"),
    ("uygun", "dogrulayici"),
    ("atamalar", "sadece_llm"),
    ("oneriler", "uzlastirici"),
)


class IptalEdildi(BaseException):
    """Kullanıcı işi durdurdu.

    BaseException, çünkü doğrulayıcı, uzlaştırıcı ve sadece LLM yöntemi LLM hatalarını
    `except Exception` ile yakalayıp yola devam eder; durdurma onlara takılmamalı.
    """


def ajan_kimligi(json_semasi: dict | None) -> str:
    alanlar = (json_semasi or {}).get("properties") or {}
    return next((ajan for alan, ajan in _AJAN_ALANI if alan in alanlar), "diger")


def cevap_ozeti(ajan: str, cevap: str) -> tuple[str, bool]:
    """Cevabın tek satırlık özeti ve dikkat isteyip istemediği. Okunamayan cevap da söylenir."""
    try:
        veri = json_ayikla(cevap)
    except ValueError:
        return "cevapta JSON yok", True
    if isinstance(veri, list):
        veri = {"kosullar": veri, "atamalar": veri}
    if not isinstance(veri, dict):
        return "", False
    if ajan == "ayristirici":
        n = len(veri.get("kosullar") or [])
        return f"{n} koşul", n == 0
    if ajan == "dogrulayici":
        if veri.get("uygun"):
            return "uygun", False
        sorunlar = [str(s) for s in veri.get("sorunlar") or [] if str(s).strip()]
        return "uygun değil" + (f": {sorunlar[0]}" if sorunlar else ""), True
    if ajan == "uzlastirici":
        return f"{len(veri.get('oneriler') or [])} öneri", False
    if ajan == "sadece_llm":
        if veri.get("cozum_var") is False:
            return "“çözüm yok” dedi", False
        return f"{len(veri.get('atamalar') or [])} atama", False
    return "", False


class IzleyenIstemci(LLMIstemci):
    """Sardığı istemcinin her çağrısını `is_` kaydına yazar (bkz. islemler.Is).

    `istek_no` çağrıların hangi isteğe ait olduğunu söyler; yorumlama sırasında panel işi ayarlar.
    `kayit_hizinda`: kayıttan oynatırken her cevap, kaydedilirken sürdüğü kadar bekletilir; adımlar
    canlıdaki gibi sırayla izlenebilir. Canlı modelde etkisi yok.
    """

    def __init__(self, ic: LLMIstemci, is_, kayit_hizinda: bool = False):
        self.ic = ic
        self.is_ = is_
        self.kayit_hizinda = kayit_hizinda
        self.istek_no: int | None = None
        self._denemeler: Counter = Counter()

    model = property(lambda self: getattr(self.ic, "model", None))
    oynatma = property(lambda self: getattr(self.ic, "oynatma", False))
    cagri_sayisi = property(lambda self: self.ic.cagri_sayisi)
    prompt_token = property(lambda self: self.ic.prompt_token)
    cevap_token = property(lambda self: self.ic.cevap_token)
    kesilen_cevap = property(lambda self: self.ic.kesilen_cevap)

    def bilgi(self) -> dict:
        return self.ic.bilgi()

    def sohbet(self, mesajlar: list[dict], json_semasi: dict | None = None) -> str:
        self.is_.durdurulduysa_birak()
        ajan = ajan_kimligi(json_semasi)
        self._denemeler[(ajan, self.istek_no)] += 1
        c = self.is_.cagri_basla(
            ajan, mesajlar, json_semasi, istek_no=self.istek_no, deneme=self._denemeler[(ajan, self.istek_no)]
        )
        token = self.ic.prompt_token, self.ic.cevap_token
        try:
            cevap = self.ic.sohbet(mesajlar, json_semasi)
        except Exception as e:
            self.is_.cagri_bitir(c, hata=str(e))
            raise
        kayit_suresi = getattr(self.ic, "son_kayit_suresi", None)
        if self.kayit_hizinda and self.oynatma and kayit_suresi:
            self.is_.bekle(kayit_suresi)
        ozet, dikkat = cevap_ozeti(ajan, cevap)
        self.is_.cagri_bitir(
            c,
            cevap=cevap,
            ozet=ozet,
            dikkat=dikkat,
            # Sunucu bildirmediyse ya da cevap kayıttan geldiyse token sayısı yoktur
            prompt_token=(self.ic.prompt_token - token[0]) or None,
            cevap_token=(self.ic.cevap_token - token[1]) or None,
            kayit_sure_sn=kayit_suresi,
        )
        self.is_.durdurulduysa_birak()
        return cevap
