"""Küçük örneklem için belirsizlik: Wilson aralığı ve kesin McNemar testi.

Deneylerde birim istek ya da senaryodur. Sıcaklık 0'da aynı birimin tekrarları neredeyse aynı
çıkar, birbirinden bağımsız değildir; bu yüzden n her zaman farklı birim sayısıdır, koşu sayısı
değil (docs/BELIRSIZLIK.md). Yalnızca standart kütüphane kullanılır.
"""

from __future__ import annotations

import math

Z95 = 1.959963984540054  # standart normalin %97,5 yüzdeliği


def wilson(oran: float, n: int, z: float = Z95) -> tuple[float, float]:
    """Oranın Wilson skor aralığı (varsayılan %95); n bağımsız birim sayısıdır.

    oran tekrarların ortalaması da olabilir (0 ile 1 arası her değer); aralık yine n birimle
    hesaplanır. Küçük n'de ve 0 ya da 1'e yakın oranlarda normal yaklaşımından (p ± z·se)
    güvenilirdir: sınırlar 0-1 dışına taşmaz, 0/7 için de aralık verir.
    """
    if n <= 0:
        raise ValueError("n pozitif olmalı")
    if not 0.0 <= oran <= 1.0:
        raise ValueError("oran 0 ile 1 arasında olmalı")
    z2 = z * z
    payda = 1 + z2 / n
    merkez = (oran + z2 / (2 * n)) / payda
    yari = z * math.sqrt(oran * (1 - oran) / n + z2 / (4 * n * n)) / payda
    return max(0.0, merkez - yari), min(1.0, merkez + yari)


def mcnemar_p(b: int, c: int) -> float:
    """Kesin (binom) McNemar testi, iki yönlü p değeri.

    Aynı birimlerde iki yöntem kıyaslanır. b: yalnızca A'nın başardığı birim sayısı, c: yalnızca
    B'nin başardığı. İkisinin de başardığı ya da başaramadığı birimler testi etkilemez.
    """
    if b < 0 or c < 0:
        raise ValueError("sayılar negatif olamaz")
    n = b + c
    if n == 0:
        return 1.0
    kuyruk = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * kuyruk)


def cogunluk(basarilar: list[bool]) -> bool:
    """Tekrarların yarısından fazlasında başarılı mı? (Yarı yarıya başarısız sayılır.)"""
    return sum(bool(b) for b in basarilar) * 2 > len(basarilar)


def p_metni(p: float) -> str:
    """p değeri: 0.001'in altı "<0.001", gerisi üç basamak."""
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def aralik_metni(oran: float, n: int, basamak: int = 2) -> str:
    """"0.83 [0.69–0.92]" biçimi."""
    alt, ust = wilson(oran, n)
    return f"{oran:.{basamak}f} [{alt:.{basamak}f}–{ust:.{basamak}f}]"
