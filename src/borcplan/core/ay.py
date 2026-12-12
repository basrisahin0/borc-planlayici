"""Ay (yıl-ay) yardımcıları.

Aylar içeride tek bir tam sayı olarak tutulur: ``yil * 12 + (ay - 1)``.
Böylece "3 ay sonrası" gibi hesaplar basit toplama olur.
"""

from __future__ import annotations

from datetime import date

AY_ADLARI = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]
AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def ay(yil: int, ay_no: int) -> int:
    if not 1 <= ay_no <= 12:
        raise ValueError(f"Geçersiz ay: {ay_no}")
    return yil * 12 + (ay_no - 1)


def yil_ay(a: int) -> tuple[int, int]:
    return a // 12, a % 12 + 1


def tarihten(t: date) -> int:
    """Tarihin içinde bulunduğu ay."""
    return ay(t.year, t.month)


def ayin_biri(a: int) -> date:
    y, m = yil_ay(a)
    return date(y, m, 1)


def metin(a: int) -> str:
    """Veritabanı biçimi: 'YYYY-MM'."""
    y, m = yil_ay(a)
    return f"{y:04d}-{m:02d}"


def metinden(s: str) -> int:
    s = s.strip()
    try:
        y, m = s.split("-")
        return ay(int(y), int(m))
    except (ValueError, AttributeError) as e:
        raise ValueError(f"Geçersiz ay metni: {s!r}") from e


def ad(a: int) -> str:
    """Ekranda uzun ad: 'Ocak 2027'."""
    y, m = yil_ay(a)
    return f"{AY_ADLARI[m - 1]} {y}"


def kisa(a: int) -> str:
    """Ekranda kısa ad: 'Oca 27'."""
    y, m = yil_ay(a)
    return f"{AY_KISA[m - 1]} {y % 100:02d}"


def ekstre_ayi(t: date) -> int:
    """Bir kart harcamasının gireceği ekstrenin ayı.

    Hesap kesimi her ayın 1'idir. Ayın 2'sinden sonraki ayın 1'ine kadar
    (1'i dahil) yapılan harcamalar o 1'indeki ekstreye girer.
    """
    a = tarihten(t)
    return a if t.day == 1 else a + 1


def gecerli_ay(bugun: date) -> int:
    """Bugün itibarıyla içinde bulunulan ödeme ayı (son geçen 1'i)."""
    return tarihten(bugun)
