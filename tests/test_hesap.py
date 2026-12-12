"""Hesap motoru testleri. Bütün tutarlar uydurmadır."""

from datetime import date

from borcplan.core import ay as ayh
from borcplan.core.hesap import hesapla, kategori_dagilimi, maas_ay
from borcplan.core.modeller import Harcama, Kalem, Kart, Maas, Taksit, Veri

OCA27 = ayh.ay(2027, 1)
TL = 100  # 1 TL = 100 kuruş


def veri(**kw) -> Veri:
    kw.setdefault("kartlar", [Kart(1, "Kart A", 0), Kart(2, "Kart B", 0)])
    return Veri(baslangic_ay=OCA27, **kw)


def test_bos_veri_12_ay():
    p = hesapla(veri())
    assert len(p.satirlar) == 12
    assert p.borcsuz_ay is None
    assert p.baslangic_borcu == 0
    assert all(s.kalan == 0 and s.birikim == 0 for s in p.satirlar)


def test_maas_ve_zam():
    maaslar = [Maas(1, 30_000 * TL, OCA27), Maas(2, 36_000 * TL, OCA27 + 6)]
    assert maas_ay(maaslar, OCA27 - 1) == 0
    assert maas_ay(maaslar, OCA27 + 5) == 30_000 * TL
    assert maas_ay(maaslar, OCA27 + 6) == 36_000 * TL
    # Aynı ay için düzeltme: son eklenen geçerli
    maaslar.append(Maas(3, 31_000 * TL, OCA27))
    assert maas_ay(maaslar, OCA27) == 31_000 * TL

    p = hesapla(veri(maaslar=maaslar[:2]))
    assert p.satir(OCA27).maas == 30_000 * TL
    assert p.satir(OCA27 + 6).maas == 36_000 * TL


def test_baslangic_borcu_yalniz_ilk_ekstrede():
    v = veri(kartlar=[Kart(1, "A", 5_000 * TL)], maaslar=[Maas(1, 20_000 * TL, OCA27)])
    p = hesapla(v)
    assert p.satir(OCA27).kart_ekstreleri[1] == 5_000 * TL
    assert p.satir(OCA27 + 1).kart_ekstreleri[1] == 0
    assert p.baslangic_borcu == 5_000 * TL
    assert p.borcsuz_ay == OCA27
    assert p.satir(OCA27).kalan_borc == 0


def test_taksit_iki_kez_sayilmaz():
    """Başlangıç borcu taksitleri içermez; taksit her ay ayrı eklenir."""
    v = veri(
        kartlar=[Kart(1, "A", 2_000 * TL)],
        taksitler=[Taksit(1, "Telefon", 1, 1_000 * TL, 3, OCA27)],
    )
    p = hesapla(v)
    assert p.satir(OCA27).kart_ekstreleri[1] == 3_000 * TL
    assert p.satir(OCA27 + 1).kart_ekstreleri[1] == 1_000 * TL
    assert p.satir(OCA27 + 2).kart_ekstreleri[1] == 1_000 * TL
    assert p.satir(OCA27 + 3).kart_ekstreleri[1] == 0
    assert p.baslangic_borcu == 5_000 * TL
    assert [p.satir(OCA27 + i).kalan_borc for i in range(4)] == [2_000 * TL, 1_000 * TL, 0, 0]
    assert p.borcsuz_ay == OCA27 + 2


def test_harcama_ekstre_donemi():
    v = veri(
        harcamalar=[
            Harcama(1, date(2026, 12, 2), 100 * TL, "Market", 1),  # Ocak ekstresi
            Harcama(2, date(2027, 1, 1), 200 * TL, "Market", 1),   # Ocak ekstresi (1'i dahil)
            Harcama(3, date(2027, 1, 2), 400 * TL, "Market", 1),   # Şubat ekstresi
            Harcama(4, date(2027, 1, 20), 800 * TL, "Yemek", 2),   # Şubat, B kartı
            Harcama(5, date(2026, 11, 20), 999 * TL, "Market", 1), # başlangıçtan önce: sayılmaz
        ]
    )
    p = hesapla(v)
    assert p.satir(OCA27).kart_ekstreleri == {1: 300 * TL, 2: 0}
    assert p.satir(OCA27 + 1).kart_ekstreleri == {1: 400 * TL, 2: 800 * TL}
    assert p.kapsam_disi_harcama == 1


def test_yeni_taksit_alis_ayina_gore():
    """Ocak'ta alınan taksitin 2. ödemesi Mart ekstresine kendiliğinden girer."""
    ilk = ayh.ekstre_ayi(date(2027, 1, 15))  # Şubat
    v = veri(taksitler=[Taksit(1, "Laptop", 1, 2_500 * TL, 6, ilk)])
    p = hesapla(v)
    assert p.satir(OCA27).kart_ekstreleri[1] == 0
    assert p.satir(OCA27 + 1).kart_ekstreleri[1] == 2_500 * TL
    assert p.satir(OCA27 + 2).kart_ekstreleri[1] == 2_500 * TL
    assert p.borcsuz_ay == OCA27 + 6


def test_nakit_harcama_kendi_ayina():
    v = veri(harcamalar=[Harcama(1, date(2027, 1, 20), 300 * TL, "Yemek", None, zorunlu=False)])
    p = hesapla(v)
    assert p.satir(OCA27).nakit_harcama == 300 * TL
    assert p.satir(OCA27 + 1).nakit_harcama == 0


def test_kalemler_tek_ve_tekrarli():
    v = veri(
        kalemler=[
            Kalem(1, "gelir", "İkramiye", 10_000 * TL, OCA27 + 2),
            Kalem(2, "gider", "Kira", 8_000 * TL, OCA27, tekrarli=True),
            Kalem(3, "gider", "Aidat", 500 * TL, OCA27, tekrarli=True, bitis_ay=OCA27 + 1),
            Kalem(4, "gelir", "Kira geliri", 3_000 * TL, OCA27 + 1, tekrarli=True, bitis_ay=OCA27 + 2),
        ]
    )
    p = hesapla(v)
    assert [p.satir(OCA27 + i).ek_gelir for i in range(4)] == [0, 3_000 * TL, 13_000 * TL, 0]
    assert [p.satir(OCA27 + i).kart_disi_gider for i in range(4)] == [8_500 * TL, 8_500 * TL, 8_000 * TL, 8_000 * TL]


def test_kart_disi_taksit_kredi():
    v = veri(taksitler=[Taksit(1, "Kredi", None, 4_000 * TL, 2, OCA27)])
    p = hesapla(v)
    assert p.satir(OCA27).kart_disi_taksit == 4_000 * TL
    assert p.satir(OCA27).kart_toplam == 0
    assert p.borcsuz_ay == OCA27 + 1


def test_birikim_ve_acik():
    v = veri(
        maaslar=[Maas(1, 10_000 * TL, OCA27)],
        kalemler=[Kalem(1, "gider", "Tatil", 25_000 * TL, OCA27 + 1)],
    )
    p = hesapla(v)
    assert [p.satir(OCA27 + i).kalan for i in range(3)] == [10_000 * TL, -15_000 * TL, 10_000 * TL]
    # Açık birikimden düşer, birikim eksiye de inebilir ve görünür
    assert [p.satir(OCA27 + i).birikim for i in range(3)] == [10_000 * TL, -5_000 * TL, 5_000 * TL]


def test_ufuk_son_taksite_kadar_uzar():
    v = veri(taksitler=[Taksit(1, "Uzun", 1, 100 * TL, 24, OCA27)])
    p = hesapla(v)
    assert p.son_ay == OCA27 + 23
    assert p.borcsuz_ay == OCA27 + 23


def test_silinmis_karta_bagli_kayit_kaybolmaz():
    v = veri(kartlar=[], taksitler=[Taksit(1, "X", 9, 100 * TL, 1, OCA27)])
    p = hesapla(v)
    assert p.satir(OCA27).kart_toplam == 100 * TL


def test_hepsi_tam_sayi():
    v = veri(
        kartlar=[Kart(1, "A", 12_345)],
        taksitler=[Taksit(1, "T", 1, 33_333, 3, OCA27)],
        maaslar=[Maas(1, 1_000_001, OCA27)],
        harcamalar=[Harcama(1, date(2027, 1, 5), 101, "Market", 1)],
    )
    for s in hesapla(v).satirlar:
        for deger in (s.gelir, s.odeme, s.kalan, s.birikim, s.kalan_borc):
            assert type(deger) is int


def test_kategori_dagilimi():
    v = veri(
        harcamalar=[
            Harcama(1, date(2027, 1, 5), 300 * TL, "Market", 1, zorunlu=True),
            Harcama(2, date(2027, 1, 6), 100 * TL, "Eğlence", 1, zorunlu=False),
            Harcama(3, date(2027, 2, 6), 999 * TL, "Market", 1),
        ],
        kalemler=[Kalem(1, "gider", "Kira", 1_000 * TL, OCA27, tekrarli=True, kategori="Ev")],
    )
    o = kategori_dagilimi(v, OCA27, OCA27)
    assert o.kategoriler == {"Ev": 1_000 * TL, "Market": 300 * TL, "Eğlence": 100 * TL}
    assert o.zorunlu == 1_300 * TL
    assert o.keyfi == 100 * TL
    assert o.toplam == 1_400 * TL
    g = kategori_dagilimi(v, OCA27, OCA27, sabit_dahil=False)
    assert g.kategoriler == {"Market": 300 * TL, "Eğlence": 100 * TL}
    assert (g.zorunlu, g.keyfi) == (300 * TL, 100 * TL)


def test_ay_dokumu_projeksiyonla_tutarli():
    from borcplan.core.hesap import ay_dokumu

    v = veri(
        kartlar=[Kart(1, "Kart A", 1_000 * TL)],
        taksitler=[Taksit(1, "Telefon", 1, 500 * TL, 3, OCA27), Taksit(2, "Kredi", None, 2_000 * TL, 2, OCA27)],
        harcamalar=[Harcama(1, date(2026, 12, 10), 300 * TL, "Market", 1),
                    Harcama(2, date(2027, 1, 10), 50 * TL, "Yemek", None)],
        maaslar=[Maas(1, 30_000 * TL, OCA27)],
        kalemler=[Kalem(1, "gider", "Kira", 8_000 * TL, OCA27, tekrarli=True),
                  Kalem(2, "gelir", "Prim", 1_000 * TL, OCA27)],
    )
    p = hesapla(v)
    for a in (OCA27, OCA27 + 1, OCA27 + 2):
        d = ay_dokumu(v, a)
        gelir = sum(x.tutar for x in d if x.grup == "Gelir")
        odeme = sum(x.tutar for x in d if x.grup != "Gelir")
        assert gelir == p.satir(a).gelir
        assert odeme == p.satir(a).odeme
    from borcplan.core.hesap import DEVREDEN, HARCAMALAR, SABIT, TAKSITLER

    d = ay_dokumu(v, OCA27)
    ozet = [(x.grup, x.ad, x.tutar, x.yer) for x in d]
    assert (DEVREDEN, "Başlangıç borcu", 1_000 * TL, "Kart A") in ozet
    assert (TAKSITLER, "Kredi (1/2)", 2_000 * TL, "Kart dışı") in ozet
    assert (HARCAMALAR, "1 harcama", 300 * TL, "Kart A") in ozet
    assert (HARCAMALAR, "1 harcama", 50 * TL, "Nakit") in ozet
    assert (SABIT, "Kira", 8_000 * TL, "Kart dışı") in ozet
    s = p.satir(OCA27)
    toplam = lambda g: sum(x.tutar for x in d if x.grup == g)  # noqa: E731
    assert toplam(TAKSITLER) == s.taksit_odemesi
    assert toplam(HARCAMALAR) == s.gundelik_harcama
    assert toplam(SABIT) == s.sabit_gider
    assert toplam(DEVREDEN) == s.devreden_borc


def test_ture_gore_ayrim_odemeye_esit():
    v = veri(
        kartlar=[Kart(1, "A", 700 * TL), Kart(2, "B", 0)],
        taksitler=[Taksit(1, "Telefon", 1, 1_000 * TL, 3, OCA27), Taksit(2, "Kredi", None, 2_000 * TL, 2, OCA27)],
        harcamalar=[Harcama(1, date(2026, 12, 10), 300 * TL, "Market", 1),
                    Harcama(2, date(2027, 1, 10), 50 * TL, "Yemek", None),
                    Harcama(3, date(2027, 1, 12), 400 * TL, "Giyim", 2)],
        kalemler=[Kalem(1, "gider", "Kira", 8_000 * TL, OCA27, tekrarli=True)],
    )
    p = hesapla(v)
    o, s = p.satir(OCA27), p.satir(OCA27 + 1)
    assert (o.taksit_odemesi, o.gundelik_harcama, o.sabit_gider, o.devreden_borc) == (
        3_000 * TL, 350 * TL, 8_000 * TL, 700 * TL)
    assert (s.taksit_odemesi, s.gundelik_harcama, s.devreden_borc) == (3_000 * TL, 400 * TL, 0)
    for x in p.satirlar:
        assert x.taksit_odemesi + x.gundelik_harcama + x.sabit_gider + x.devreden_borc == x.odeme
        assert x.kart_taksit + x.kart_harcama + x.devreden_borc == x.kart_toplam
