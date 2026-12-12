from datetime import date

from borcplan.core import ay as ayh
from borcplan.core.modeller import Kalem, Kart, Maas, Taksit, Veri
from borcplan.core.taksit_analiz import aylik_yuk, kalan_borc_serisi, odenmis_mi, taksit_durumu, taksit_ozeti

OCA27 = ayh.ay(2027, 1)
TL = 100


def veri():
    return Veri(
        baslangic_ay=OCA27,
        kartlar=[Kart(1, "A"), Kart(2, "B")],
        taksitler=[
            Taksit(1, "Telefon", 1, 1_000 * TL, 4, OCA27),
            Taksit(2, "Laptop", 2, 3_000 * TL, 2, OCA27 + 1),
            Taksit(3, "Kredi", None, 500 * TL, 3, OCA27),
        ],
        maaslar=[Maas(1, 10_000 * TL, OCA27)],
        kalemler=[Kalem(1, "gelir", "Prim", 10_000 * TL, OCA27 + 1)],
    )


def test_odenmis_mi_ayin_birinde():
    assert not odenmis_mi(OCA27, date(2026, 12, 31))
    assert odenmis_mi(OCA27, date(2027, 1, 1))
    assert not odenmis_mi(OCA27 + 1, date(2027, 1, 31))


def test_taksit_durumu():
    t = veri().taksitler[0]
    assert (taksit_durumu(t, date(2026, 12, 12)).odenen, taksit_durumu(t, date(2026, 12, 12)).kalan) == (0, 4)
    d = taksit_durumu(t, date(2027, 2, 15))
    assert (d.odenen, d.kalan, d.kalan_tutar, d.odenen_tutar, d.bitti) == (2, 2, 2_000 * TL, 2_000 * TL, False)
    assert taksit_durumu(t, date(2027, 4, 1)).bitti


def test_taksit_ozeti():
    o = taksit_ozeti(veri(), OCA27 + 1, date(2027, 2, 10))
    assert o.aktif_sayi == 3
    assert o.bu_ay_yuku == 4_500 * TL
    assert o.bu_ay_gelir == 20_000 * TL
    assert o.gelir_orani == 23  # 4.500 / 20.000 = %22,5 -> 23
    # Ocak ve Şubat ödendi: Telefon 2, Laptop 1, Kredi 1 kaldı
    assert o.kalan_borc == 2_000 * TL + 3_000 * TL + 500 * TL
    assert o.son_ay == OCA27 + 3


def test_aylik_yuk():
    y = aylik_yuk(veri(), OCA27, OCA27 + 4)
    assert y.gruplar == [2, 1, None]  # en büyük toplam önce
    assert y.tutarlar[1] == [1_000 * TL] * 4 + [0]
    assert y.tutarlar[2] == [0, 3_000 * TL, 3_000 * TL, 0, 0]
    assert y.tutarlar[None] == [500 * TL] * 3 + [0, 0]
    assert [y.toplam(i) for i in range(5)] == [1_500 * TL, 4_500 * TL, 4_500 * TL, 1_000 * TL, 0]
    assert y.oran(0) == 15 and y.oran(1) == 23
    assert y.kalemler[1] == [("Laptop", 3_000 * TL), ("Telefon", 1_000 * TL), ("Kredi", 500 * TL)]


def test_kalan_borc_serisi():
    s = kalan_borc_serisi(veri(), OCA27 - 1, OCA27 + 3)
    # ilk değer: hiç ödeme yapılmadan önce
    assert s[1] == [4_000 * TL, 3_000 * TL, 2_000 * TL, 1_000 * TL, 0]
    assert s[2] == [6_000 * TL, 6_000 * TL, 3_000 * TL, 0, 0]
    assert s[None] == [1_500 * TL, 1_000 * TL, 500 * TL, 0, 0]


def test_gelir_yoksa_oran_yok():
    v = veri()
    v.maaslar = []
    v.kalemler = []
    assert taksit_ozeti(v, OCA27, date(2027, 1, 5)).gelir_orani is None
    assert aylik_yuk(v, OCA27, OCA27).oran(0) is None
