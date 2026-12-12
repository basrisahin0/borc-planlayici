"""Veri modelleri. Tutarlar kuruş (int), aylar ay indeksi (int)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Kart:
    id: int
    ad: str
    # İlk ekstreye girecek, taksitler HARİÇ borç.
    baslangic_borcu: int = 0


@dataclass(frozen=True)
class Taksit:
    id: int
    ad: str
    kart_id: int | None  # None: kart dışı (ör. kredi)
    aylik: int
    sayi: int  # ilk_ay dahil kaç ödeme kaldı
    ilk_ay: int

    @property
    def son_ay(self) -> int:
        return self.ilk_ay + self.sayi - 1

    @property
    def toplam(self) -> int:
        return self.aylik * self.sayi

    def odeme(self, a: int) -> int:
        return self.aylik if self.ilk_ay <= a <= self.son_ay else 0


@dataclass(frozen=True)
class Harcama:
    id: int
    tarih: date
    tutar: int
    kategori: str
    kart_id: int | None  # None: nakit / hesaptan
    notu: str = ""
    zorunlu: bool = True


@dataclass(frozen=True)
class Maas:
    id: int
    tutar: int
    gecerli_ay: int  # bu aydan itibaren geçerli (zam için ileri tarih)


@dataclass(frozen=True)
class Kalem:
    """Ek gelir ya da kart dışı gider. Tek seferlik ya da tekrarlı."""

    id: int
    tur: str  # "gelir" | "gider"
    ad: str
    tutar: int
    baslangic_ay: int
    tekrarli: bool = False
    bitis_ay: int | None = None  # tekrarlıda None = süresiz
    kategori: str = ""
    zorunlu: bool = True

    def tutar_ay(self, a: int) -> int:
        if not self.tekrarli:
            return self.tutar if a == self.baslangic_ay else 0
        if a < self.baslangic_ay:
            return 0
        if self.bitis_ay is not None and a > self.bitis_ay:
            return 0
        return self.tutar


@dataclass
class Veri:
    """Hesaplamaya giren her şey."""

    baslangic_ay: int
    kartlar: list[Kart] = field(default_factory=list)
    taksitler: list[Taksit] = field(default_factory=list)
    harcamalar: list[Harcama] = field(default_factory=list)
    maaslar: list[Maas] = field(default_factory=list)
    kalemler: list[Kalem] = field(default_factory=list)
