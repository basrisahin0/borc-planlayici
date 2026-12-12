"""Kaydetmeden denenen senaryolar: yeni taksit ve erken kapatma."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from .hesap import Projeksiyon, TaksitPlani, hesapla
from .modeller import Taksit, Veri

GECICI_ID = -1

EN_AZ_KALAN = "en_az_kalan"
EN_YUKSEK_AYLIK = "en_yuksek_aylik"


@dataclass
class Karsilastirma:
    mevcut: Projeksiyon
    yeni: Projeksiyon

    def fark(self, a: int) -> int:
        m, y = self.mevcut.satir(a), self.yeni.satir(a)
        return (y.kalan if y else 0) - (m.kalan if m else 0)

    @property
    def aylar(self) -> list[int]:
        return [s.ay for s in self.yeni.satirlar]


def _ayni_ufukla(eski: Veri, yeni: Veri, **kw) -> Karsilastirma:
    once = hesapla(yeni, **kw)
    mevcut = hesapla(eski, bitis_ay=once.son_ay)
    yeni_p = hesapla(yeni, bitis_ay=max(once.son_ay, mevcut.son_ay), **kw)
    return Karsilastirma(mevcut, yeni_p)


def alirsam(veri: Veri, ad: str, kart_id: int | None, aylik: int, sayi: int, ilk_ay: int) -> Karsilastirma:
    """Yeni bir taksitin etkisini veriyi değiştirmeden hesaplar."""
    if aylik <= 0 or sayi <= 0:
        raise ValueError("Aylık tutar ve taksit sayısı sıfırdan büyük olmalı.")
    yeni_t = Taksit(GECICI_ID, ad or "Yeni taksit", kart_id, aylik, sayi, ilk_ay)
    yeni_veri = replace(veri, taksitler=[*veri.taksitler, yeni_t])
    return _ayni_ufukla(veri, yeni_veri)


@dataclass
class ErkenKapatmaSonucu:
    karsilastirma: Karsilastirma
    plan: TaksitPlani
    ek_odemeler: dict[int, int]  # ay -> fazladan ödeme
    kapanis: dict[int, tuple[int, int]] = field(default_factory=dict)  # taksit_id -> (eski son ay, yeni son ay)
    kullanilmayan: int = 0  # borç varken kullanılamayan fazladan tutar (taksit henüz başlamamış)


def erken_kapatma(
    veri: Veri,
    *,
    aylik_ekstra: int = 0,
    ekstra_baslangic: int | None = None,
    tek_sefer: int = 0,
    tek_sefer_ay: int | None = None,
    strateji: str = EN_AZ_KALAN,
) -> ErkenKapatmaSonucu:
    """Fazladan ödemeyle taksitlerin ne zaman kapanacağını hesaplar.

    Her ay önce normal taksitler ödenir. Sonra o ayın fazladan parası
    (aylık ekstra + varsa tek seferlik) stratejiye göre seçilen taksitlerin
    kalan bakiyesinden düşülür. Kısmi ödeme taksitin sonundan kısaltır.
    Henüz başlamamış taksitler (ilk ayı gelmemiş) erken kapatılmaz.
    Faiz dikkate alınmaz.
    """
    if aylik_ekstra < 0 or tek_sefer < 0:
        raise ValueError("Fazladan ödeme eksi olamaz.")
    if strateji not in (EN_AZ_KALAN, EN_YUKSEK_AYLIK):
        raise ValueError(f"Bilinmeyen strateji: {strateji}")
    bas = veri.baslangic_ay
    if ekstra_baslangic is None:
        ekstra_baslangic = bas
    taksitler = list(veri.taksitler)
    bakiye = {t.id: t.toplam for t in taksitler}
    # Başlangıçtan önce düşen ödemeler zaten yapılmış sayılır
    for t in taksitler:
        if t.ilk_ay < bas:
            bakiye[t.id] -= t.aylik * min(t.sayi, bas - t.ilk_ay)

    plan: TaksitPlani = {t.id: {} for t in taksitler}
    ekstra_taksit: dict[int, dict[int, int]] = {t.id: {} for t in taksitler}
    ek_odemeler: dict[int, int] = {}
    kullanilmayan = 0

    son = max([t.son_ay for t in taksitler] + [bas])
    if tek_sefer_ay is not None:
        son = max(son, tek_sefer_ay)

    for a in range(bas, son + 1):
        for t in taksitler:
            if a >= t.ilk_ay and bakiye[t.id] > 0:
                odeme = min(t.aylik, bakiye[t.id])
                plan[t.id][a] = odeme
                bakiye[t.id] -= odeme
        havuz = 0
        if aylik_ekstra and a >= ekstra_baslangic:
            havuz += aylik_ekstra
        if tek_sefer and a == tek_sefer_ay:
            havuz += tek_sefer
        if not havuz:
            continue
        adaylar = [t for t in taksitler if t.ilk_ay <= a and bakiye[t.id] > 0]
        if strateji == EN_AZ_KALAN:
            adaylar.sort(key=lambda t: (bakiye[t.id], t.id))
        else:
            adaylar.sort(key=lambda t: (-t.aylik, bakiye[t.id], t.id))
        for t in adaylar:
            if havuz == 0:
                break
            x = min(havuz, bakiye[t.id])
            bakiye[t.id] -= x
            havuz -= x
            ek_odemeler[a] = ek_odemeler.get(a, 0) + x
            ekstra_taksit[t.id][a] = x
        if havuz and any(b > 0 for b in bakiye.values()):
            kullanilmayan += havuz

    kapanis = {}
    for t in taksitler:
        aylar = list(plan[t.id]) + list(ekstra_taksit[t.id])
        kapanis[t.id] = (t.son_ay, max(aylar) if aylar else t.son_ay)

    mevcut = hesapla(veri)
    yeni = hesapla(veri, plan=plan, ek_odemeler=ek_odemeler, bitis_ay=mevcut.son_ay)
    return ErkenKapatmaSonucu(
        karsilastirma=Karsilastirma(mevcut, yeni),
        plan=plan,
        ek_odemeler=ek_odemeler,
        kapanis=kapanis,
        kullanilmayan=kullanilmayan,
    )

