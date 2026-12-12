from datetime import date

import pytest

from borcplan.core import ay as ayh
from borcplan.core.para import TutarHatasi, ayristir, bicimle, girdi_metni, yuzde


# ---- ekstre dönemi -------------------------------------------------------
@pytest.mark.parametrize(
    "tarih, beklenen",
    [
        (date(2026, 12, 2), (2027, 1)),   # ayın 2'si -> sonraki ayın ekstresi
        (date(2026, 12, 31), (2027, 1)),
        (date(2027, 1, 1), (2027, 1)),    # 1'i dahil -> aynı günün ekstresi
        (date(2027, 1, 2), (2027, 2)),
        (date(2027, 12, 15), (2028, 1)),  # yıl geçişi
        (date(2028, 2, 29), (2028, 3)),   # artık yıl
    ],
)
def test_ekstre_ayi(tarih, beklenen):
    assert ayh.yil_ay(ayh.ekstre_ayi(tarih)) == beklenen


def test_ay_donusumleri():
    a = ayh.ay(2027, 1)
    assert ayh.metin(a) == "2027-01"
    assert ayh.metinden("2027-01") == a
    assert ayh.ad(a + 11) == "Aralık 2027"
    assert ayh.kisa(a + 12) == "Oca 28"
    assert ayh.ayin_biri(a) == date(2027, 1, 1)
    with pytest.raises(ValueError):
        ayh.metinden("2027-13")
    with pytest.raises(ValueError):
        ayh.metinden("abc")


# ---- tutar ayrıştırma ----------------------------------------------------
@pytest.mark.parametrize(
    "metin, kurus",
    [
        ("1.234,56", 123456),
        ("1234,56", 123456),
        ("1234,5", 123450),
        ("1234", 123400),
        ("1.234", 123400),
        ("1.234.567,89", 123456789),
        ("12.5", 1250),
        ("12.50", 1250),
        ("0,01", 1),
        (",5", 50),
        (" 250 ₺ ", 25000),
        ("250 TL", 25000),
        ("0", 0),
    ],
)
def test_ayristir(metin, kurus):
    sonuc = ayristir(metin)
    assert sonuc == kurus
    assert isinstance(sonuc, int)


@pytest.mark.parametrize("metin", ["", "  ", "abc", "1,2,3", "1,234", "12,345", "1.23.4", "12.3456", "1..2", "-5", "5-"])
def test_ayristir_hatali(metin):
    # "1,234" Türkçede 1 TL 234 kuruş değil; 3 haneli kuruş reddedilir.
    with pytest.raises(TutarHatasi):
        ayristir(metin)


def test_ayristir_eksi_izinli():
    assert ayristir("-1.000,50", eksi_olabilir=True) == -100050


def test_bicimle():
    assert bicimle(123456) == "1.234,56 ₺"
    assert bicimle(-5) == "-0,05 ₺"
    assert bicimle(100000000, simge=False) == "1.000.000,00"
    assert bicimle(123450, kurussuz=True) == "1.235 ₺"
    assert bicimle(123449, kurussuz=True) == "1.234 ₺"
    assert girdi_metni(123456) == "1234,56"
    with pytest.raises(TypeError):
        bicimle(1.5)  # type: ignore[arg-type]


def test_gidis_donus():
    for k in [0, 1, 99, 100, 123456, 987654321]:
        assert ayristir(girdi_metni(k)) == k
        assert ayristir(bicimle(k)) == k


def test_yuzde():
    assert yuzde(1, 3) == 33
    assert yuzde(2, 3) == 67
    assert yuzde(1, 2) == 50
    assert yuzde(5, 0) == 0
