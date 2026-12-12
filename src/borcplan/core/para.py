"""Para yardımcıları.

Bütün tutarlar kuruş cinsinden ``int`` olarak tutulur. Bu modül metinden
kuruşa ve kuruştan metne çevirir; hiçbir yerde ``float`` kullanılmaz.
"""

from __future__ import annotations

import re


class TutarHatasi(ValueError):
    pass


_RAKAM = re.compile(r"^\d+$")


def ayristir(metin: str, *, eksi_olabilir: bool = False) -> int:
    """Türkçe yazılmış tutarı kuruşa çevirir.

    Kabul edilenler: "1.234,56", "1234,56", "1234,5", "1234", "1.234",
    "1234.56" (tek nokta ve ardından 1-2 hane ise ondalık sayılır),
    "₺", "TL" ve boşluklar yok sayılır.
    """
    if metin is None:
        raise TutarHatasi("Tutar boş olamaz.")
    s = str(metin).strip().replace("₺", "").replace("TL", "").replace("tl", "")
    s = s.replace(" ", "").replace(" ", "")
    if not s:
        raise TutarHatasi("Tutar boş olamaz.")

    isaret = 1
    if s[0] in "+-":
        if s[0] == "-":
            isaret = -1
        s = s[1:]
    if isaret < 0 and not eksi_olabilir:
        raise TutarHatasi("Tutar eksi olamaz.")

    if "," in s:
        if s.count(",") > 1:
            raise TutarHatasi(f"Geçersiz tutar: {metin}")
        tam, kesir = s.split(",")
        tam = _binlikleri_kaldir(tam, metin)
    elif "." in s:
        parcalar = s.split(".")
        if len(parcalar) == 2 and 1 <= len(parcalar[1]) <= 2:
            tam, kesir = parcalar
        else:
            tam, kesir = _binlikleri_kaldir(s, metin), ""
    else:
        tam, kesir = s, ""

    if tam == "":
        tam = "0"
    if not _RAKAM.match(tam) or (kesir and not _RAKAM.match(kesir)):
        raise TutarHatasi(f"Geçersiz tutar: {metin}")
    if len(kesir) > 2:
        raise TutarHatasi("Kuruş en fazla iki hane olabilir.")
    kesir = (kesir + "00")[:2]
    return isaret * (int(tam) * 100 + int(kesir))


def _binlikleri_kaldir(s: str, asil: str) -> str:
    if "." not in s:
        return s
    parcalar = s.split(".")
    if not parcalar[0] or len(parcalar[0]) > 3 or any(len(p) != 3 for p in parcalar[1:]):
        raise TutarHatasi(f"Geçersiz tutar: {asil}")
    return "".join(parcalar)


def bicimle(kurus: int, *, simge: bool = True, kurussuz: bool = False) -> str:
    """Kuruşu '1.234,56 ₺' biçiminde yazar."""
    if not isinstance(kurus, int):
        raise TypeError("Tutar kuruş cinsinden int olmalı.")
    isaret = "-" if kurus < 0 else ""
    k = abs(kurus)
    tam, kesir = divmod(k, 100)
    tam_metin = f"{tam:,}".replace(",", ".")
    if kurussuz:
        govde = tam_metin if kesir < 50 else f"{tam + 1:,}".replace(",", ".")
    else:
        govde = f"{tam_metin},{kesir:02d}"
    return f"{isaret}{govde}{' ₺' if simge else ''}"


def girdi_metni(kurus: int) -> str:
    """Düzenleme formuna konacak sade metin: '1234,56'."""
    isaret = "-" if kurus < 0 else ""
    tam, kesir = divmod(abs(kurus), 100)
    return f"{isaret}{tam},{kesir:02d}"


def yuzde(pay: int, payda: int) -> int:
    """Tam sayı yüzde (yarım yukarı yuvarlanır). Payda 0 ise 0."""
    if payda == 0:
        return 0
    return (pay * 200 + payda) // (payda * 2)
