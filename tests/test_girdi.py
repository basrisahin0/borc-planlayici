from datetime import date

import pytest

from borcplan.core.girdi import GirdiHatasi, tamsayi_ayristir, tarih_ayristir, tarih_metni

BUGUN = date(2027, 3, 10)


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("", BUGUN),
        ("15.01.2027", date(2027, 1, 15)),
        ("15/1/2027", date(2027, 1, 15)),
        ("15.01.27", date(2027, 1, 15)),
        ("15.01", date(2027, 1, 15)),
        ("5", date(2027, 3, 5)),
        ("29.02.2028", date(2028, 2, 29)),
    ],
)
def test_tarih(metin, beklenen):
    assert tarih_ayristir(metin, BUGUN) == beklenen


@pytest.mark.parametrize("metin", ["32.01.2027", "29.02.2027", "abc", "1.2.3.4", "15.13"])
def test_tarih_hatali(metin):
    with pytest.raises(GirdiHatasi):
        tarih_ayristir(metin, BUGUN)


def test_tarih_metni():
    assert tarih_metni(date(2027, 1, 5)) == "05.01.2027"


def test_tamsayi():
    assert tamsayi_ayristir(" 12 ", en_az=1) == 12
    with pytest.raises(GirdiHatasi):
        tamsayi_ayristir("0", en_az=1)
    with pytest.raises(GirdiHatasi):
        tamsayi_ayristir("1,5")
