from borcplan.core import ay as ayh
from borcplan.core.hesap import hesapla
from borcplan.core.modeller import Kart, Maas, Taksit, Veri
from borcplan.core.senaryo import EN_AZ_KALAN, EN_YUKSEK_AYLIK, alirsam, erken_kapatma

OCA27 = ayh.ay(2027, 1)
TL = 100


def veri(taksitler=None) -> Veri:
    return Veri(
        baslangic_ay=OCA27,
        kartlar=[Kart(1, "A", 0)],
        maaslar=[Maas(1, 20_000 * TL, OCA27)],
        taksitler=taksitler or [],
    )


def test_alirsam_veriyi_degistirmez():
    v = veri([Taksit(1, "Mevcut", 1, 1_000 * TL, 3, OCA27)])
    once = len(v.taksitler)
    k = alirsam(v, "Telefon", 1, 2_500 * TL, 12, OCA27 + 1)
    assert len(v.taksitler) == once
    assert k.mevcut.borcsuz_ay == OCA27 + 2
    assert k.yeni.borcsuz_ay == OCA27 + 12
    assert k.fark(OCA27) == 0
    assert k.fark(OCA27 + 1) == -2_500 * TL
    assert k.fark(OCA27 + 12) == -2_500 * TL
    assert k.fark(OCA27 + 13) == 0
    # İki projeksiyon aynı ay aralığını kapsar
    assert k.mevcut.son_ay == k.yeni.son_ay
    assert k.yeni.satir(k.yeni.son_ay).birikim == k.mevcut.satir(k.mevcut.son_ay).birikim - 30_000 * TL


def test_alirsam_gecersiz():
    import pytest

    with pytest.raises(ValueError):
        alirsam(veri(), "X", 1, 0, 3, OCA27)


def test_erken_kapatma_ekstrasiz_ayni():
    v = veri([Taksit(1, "T", 1, 1_000 * TL, 5, OCA27)])
    s = erken_kapatma(v)
    assert s.karsilastirma.yeni.borcsuz_ay == s.karsilastirma.mevcut.borcsuz_ay == OCA27 + 4
    assert s.ek_odemeler == {}


def test_erken_kapatma_aylik_ekstra():
    # 5 x 1.000 = 5.000. Her ay 1.000 + 1.000 fazladan -> Ocak: 1000+1000, Şubat: 1000+1000, Mart: 1000 => biter.
    v = veri([Taksit(1, "T", 1, 1_000 * TL, 5, OCA27)])
    s = erken_kapatma(v, aylik_ekstra=1_000 * TL)
    y = s.karsilastirma.yeni
    assert y.borcsuz_ay == OCA27 + 2
    assert s.kapanis[1] == (OCA27 + 4, OCA27 + 2)
    assert s.ek_odemeler == {OCA27: 1_000 * TL, OCA27 + 1: 1_000 * TL}
    assert [y.satir(OCA27 + i).kalan_borc for i in range(4)] == [3_000 * TL, 1_000 * TL, 0, 0]
    # Borç bitince fazladan para ödenmez, birikimde kalır
    assert s.kullanilmayan == 0
    # Toplam ödenen değişmez (faiz yok), sadece daha erken ödenir
    son = y.son_ay
    assert y.satir(son).birikim == s.karsilastirma.mevcut.satir(son).birikim


def test_erken_kapatma_tek_sefer_ve_kismi():
    v = veri([Taksit(1, "T", 1, 1_000 * TL, 6, OCA27)])
    s = erken_kapatma(v, tek_sefer=2_500 * TL, tek_sefer_ay=OCA27 + 1)
    # Şubat sonrası bakiye: 6000 - 2000 - 2500 = 1500 -> Mart 1000, Nisan 500
    p = s.plan[1]
    assert p[OCA27 + 2] == 1_000 * TL
    assert p[OCA27 + 3] == 500 * TL
    assert OCA27 + 4 not in p
    assert s.karsilastirma.yeni.borcsuz_ay == OCA27 + 3


def test_erken_kapatma_strateji():
    t_kucuk = Taksit(1, "Küçük bakiye", 1, 500 * TL, 2, OCA27)      # 1.000
    t_buyuk = Taksit(2, "Yüksek aylık", 1, 2_000 * TL, 5, OCA27)    # 10.000
    v = veri([t_kucuk, t_buyuk])

    s1 = erken_kapatma(v, tek_sefer=1_000 * TL, tek_sefer_ay=OCA27, strateji=EN_AZ_KALAN)
    # Ocak normal ödeme sonrası: küçük 500, büyük 8000. Önce küçük kapanır.
    assert s1.kapanis[1][1] == OCA27
    s2 = erken_kapatma(v, tek_sefer=1_000 * TL, tek_sefer_ay=OCA27, strateji=EN_YUKSEK_AYLIK)
    assert s2.kapanis[1][1] == OCA27 + 1
    assert s2.plan[2][OCA27 + 4] == 1_000 * TL  # büyük taksitin sonu kısaldı


def test_baslamamis_taksit_erken_kapatilmaz():
    v = veri([Taksit(1, "Gelecek", 1, 1_000 * TL, 3, OCA27 + 5)])
    s = erken_kapatma(v, aylik_ekstra=500 * TL)
    assert s.ek_odemeler.get(OCA27, 0) == 0
    assert s.ek_odemeler[OCA27 + 5] == 500 * TL
    assert s.kullanilmayan == 5 * 500 * TL  # Ocak-Mayıs arası kapatılacak taksit yoktu


def test_erken_kapatma_baslangic_ayi():
    v = veri([Taksit(1, "T", 1, 1_000 * TL, 6, OCA27)])
    s = erken_kapatma(v, aylik_ekstra=1_000 * TL, ekstra_baslangic=OCA27 + 2)
    assert OCA27 not in s.ek_odemeler and OCA27 + 1 not in s.ek_odemeler
    assert s.karsilastirma.yeni.borcsuz_ay == OCA27 + 3


def test_hesapla_ek_odeme_kalan_borca_dahil():
    v = veri([Taksit(1, "T", 1, 1_000 * TL, 4, OCA27)])
    s = erken_kapatma(v, tek_sefer=1_000 * TL, tek_sefer_ay=OCA27 + 1)
    y = s.karsilastirma.yeni
    assert y.baslangic_borcu == hesapla(v).baslangic_borcu == 4_000 * TL
    assert y.satir(OCA27).kalan_borc == 3_000 * TL
    assert y.satir(OCA27 + 1).kalan_borc == 1_000 * TL
    assert y.satir(OCA27 + 2).kalan_borc == 0
