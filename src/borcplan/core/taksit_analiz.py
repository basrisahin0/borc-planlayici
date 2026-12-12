"""Taksit grafikleri için hesaplar (arayüzden bağımsız)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import ay as ayh
from .hesap import maas_ay
from .modeller import Taksit, Veri

KART_DISI_ANAHTAR = None  # kart dışı (kredi vb.) grubu


def odenmis_mi(a: int, bugun: date) -> bool:
    """O ayın taksiti ödenmiş mi? Ödeme ayın 1'inde yapılır."""
    return ayh.ayin_biri(a) <= bugun


@dataclass(frozen=True)
class TaksitDurumu:
    taksit: Taksit
    odenen: int  # ödenmiş taksit adedi
    kalan: int  # kalan taksit adedi

    @property
    def kalan_tutar(self) -> int:
        return self.taksit.aylik * self.kalan

    @property
    def odenen_tutar(self) -> int:
        return self.taksit.aylik * self.odenen

    @property
    def bitti(self) -> bool:
        return self.kalan == 0


def taksit_durumu(t: Taksit, bugun: date) -> TaksitDurumu:
    odenen = sum(1 for a in range(t.ilk_ay, t.son_ay + 1) if odenmis_mi(a, bugun))
    return TaksitDurumu(t, odenen, t.sayi - odenen)


@dataclass
class TaksitOzeti:
    aktif_sayi: int  # kalanı olan taksit sayısı
    bu_ay_yuku: int  # bu ayın taksit toplamı
    bu_ay_gelir: int
    kalan_borc: int  # ödenmemiş bütün taksitlerin toplamı
    son_ay: int | None  # son taksitin ödeneceği ay

    @property
    def gelir_orani(self) -> int | None:
        """Bu ayın taksitlerinin gelire oranı (yüzde, tam sayı)."""
        if self.bu_ay_gelir <= 0:
            return None
        return (self.bu_ay_yuku * 200 + self.bu_ay_gelir) // (self.bu_ay_gelir * 2)


def taksit_ozeti(veri: Veri, bu_ay: int, bugun: date) -> TaksitOzeti:
    durumlar = [taksit_durumu(t, bugun) for t in veri.taksitler]
    aktif = [d for d in durumlar if not d.bitti]
    return TaksitOzeti(
        aktif_sayi=len(aktif),
        bu_ay_yuku=sum(t.odeme(bu_ay) for t in veri.taksitler),
        bu_ay_gelir=maas_ay(veri.maaslar, bu_ay) + sum(
            k.tutar_ay(bu_ay) for k in veri.kalemler if k.tur == "gelir"),
        kalan_borc=sum(d.kalan_tutar for d in aktif),
        son_ay=max((d.taksit.son_ay for d in aktif), default=None),
    )


@dataclass
class AylikYuk:
    aylar: list[int]
    gruplar: list[int | None]  # kart id'leri; None = kart dışı. Toplamı büyükten küçüğe.
    tutarlar: dict[int | None, list[int]]  # grup -> ay sırasıyla tutarlar
    gelirler: list[int]
    kalemler: list[list[tuple[str, int]]]  # ay sırasıyla (taksit adı, tutar)

    def toplam(self, i: int) -> int:
        return sum(self.tutarlar[g][i] for g in self.gruplar)

    def oran(self, i: int) -> int | None:
        """i. ayın taksit yükünün gelire oranı (yüzde)."""
        g = self.gelirler[i]
        if g <= 0:
            return None
        return (self.toplam(i) * 200 + g) // (g * 2)


def aylik_yuk(veri: Veri, ilk_ay: int, son_ay: int) -> AylikYuk:
    aylar = list(range(ilk_ay, son_ay + 1))
    gruplar_set: dict[int | None, int] = {}
    for t in veri.taksitler:
        gruplar_set[t.kart_id] = gruplar_set.get(t.kart_id, 0) + sum(t.odeme(a) for a in aylar)
    gruplar = [g for g, v in sorted(gruplar_set.items(), key=lambda kv: (-kv[1], kv[0] is None, kv[0] or 0))
               if v > 0]
    tutarlar = {g: [sum(t.odeme(a) for t in veri.taksitler if t.kart_id == g) for a in aylar] for g in gruplar}
    gelirler = [maas_ay(veri.maaslar, a) + sum(k.tutar_ay(a) for k in veri.kalemler if k.tur == "gelir")
                for a in aylar]
    kalemler = [sorted(((t.ad, t.aylik) for t in veri.taksitler if t.odeme(a)), key=lambda x: -x[1]) for a in aylar]
    return AylikYuk(aylar, gruplar, tutarlar, gelirler, kalemler)


def kalan_borc_serisi(veri: Veri, ilk_ay: int, son_ay: int) -> dict[int | None, list[int]]:
    """Her ayın ödemesinden SONRA kalan taksit borcu, karta göre."""
    seri: dict[int | None, list[int]] = {}
    for t in veri.taksitler:
        degerler = [t.aylik * max(0, t.son_ay - max(a, t.ilk_ay - 1)) for a in range(ilk_ay, son_ay + 1)]
        onceki = seri.get(t.kart_id)
        seri[t.kart_id] = degerler if onceki is None else [x + y for x, y in zip(onceki, degerler)]
    return {k: v for k, v in seri.items() if any(v)}
