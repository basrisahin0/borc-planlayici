"""Klavyeden girilen tarih ve sayıları ayrıştırma."""

from __future__ import annotations

import re
from datetime import date


class GirdiHatasi(ValueError):
    pass


def tarih_ayristir(metin: str, bugun: date) -> date:
    """'12.01.2027', '12/1/2027', '12.01.27', '12.01' (bu yıl), '12' (bu ay) ya da boş (bugün)."""
    s = (metin or "").strip()
    if not s:
        return bugun
    parcalar = [p for p in re.split(r"[./\-\s]+", s) if p]
    if not all(p.isdigit() for p in parcalar) or not 1 <= len(parcalar) <= 3:
        raise GirdiHatasi(f"Tarih anlaşılamadı: {metin}  (örnek: 15.01.2027)")
    gun = int(parcalar[0])
    ay = int(parcalar[1]) if len(parcalar) > 1 else bugun.month
    yil = int(parcalar[2]) if len(parcalar) > 2 else bugun.year
    if yil < 100:
        yil += 2000
    try:
        return date(yil, ay, gun)
    except ValueError as e:
        raise GirdiHatasi(f"Geçersiz tarih: {metin}") from e


def tarih_metni(t: date) -> str:
    return t.strftime("%d.%m.%Y")


def tamsayi_ayristir(metin: str, *, en_az: int = 0, ad: str = "Sayı") -> int:
    s = (metin or "").strip()
    if not s.isdigit():
        raise GirdiHatasi(f"{ad} tam sayı olmalı.")
    n = int(s)
    if n < en_az:
        raise GirdiHatasi(f"{ad} en az {en_az} olmalı.")
    return n
