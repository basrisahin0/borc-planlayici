"""Grafikler ekran açmadan (Agg) çizilebiliyor mu?"""

from datetime import date

import matplotlib

matplotlib.use("Agg")

from borcplan.core import ay as ayh  # noqa: E402
from borcplan.core.hesap import hesapla, kategori_dagilimi  # noqa: E402
from borcplan.core.modeller import Harcama, Kart, Maas, Taksit, Veri  # noqa: E402
from borcplan.core.senaryo import alirsam, erken_kapatma  # noqa: E402
from borcplan.ui import grafikler as g  # noqa: E402

OCA27 = ayh.ay(2027, 1)


def _veri(**kw):
    return Veri(
        baslangic_ay=OCA27,
        kartlar=[Kart(1, "A", 100_000)],
        taksitler=[Taksit(1, "T", 1, 50_000, 6, OCA27)],
        maaslar=[Maas(1, 1_000_000, OCA27)],
        harcamalar=[Harcama(1, date(2027, 1, 5), 20_000, "Market", 1, zorunlu=False)],
        **kw,
    )


def test_tum_grafikler_cizilir(tmp_path):
    v = _veri()
    p = hesapla(v)
    fig = g.yeni_figur(10, 8)
    axler = fig.subplots(3, 3).flatten()
    assert g.borc_grafigi(axler[0], p) is not None
    ip = g.nakit_grafigi(axler[1], p)
    assert len(ip.xler) == len(ip.metinler) == 12
    assert g.birikim_grafigi(axler[2], p) is not None
    assert g.kategori_grafigi(axler[3], axler[4], kategori_dagilimi(v, OCA27, OCA27), "Ocak") is not None
    k = alirsam(v, "X", 1, 10_000, 3, OCA27 + 1)
    assert g.karsilastirma_grafigi(axler[5], k.mevcut, k.yeni, alan="birikim", baslik="B") is not None
    s = erken_kapatma(v, aylik_ekstra=10_000)
    g.karsilastirma_grafigi(axler[6], s.karsilastirma.mevcut, s.karsilastirma.yeni, alan="kalan_borc", baslik="K")
    assert g.taksit_takvimi(axler[7], [("T", OCA27, OCA27 + 5, "6 ay")], OCA27) is not None
    fig.savefig(tmp_path / "x.png")


def test_taksit_grafikleri(tmp_path):
    from borcplan.core.taksit_analiz import aylik_yuk, kalan_borc_serisi, taksit_durumu

    v = _veri()
    v.taksitler.append(Taksit(2, "Kredi", None, 30_000, 3, OCA27 + 1))
    adlar = {1: "A", None: "Kart dışı"}
    renkler = {1: "#257de0", None: "#6a4ce2"}
    fig = g.yeni_figur(10, 6)
    a, b, c, d = fig.subplots(2, 2).flatten()
    y = aylik_yuk(v, OCA27, OCA27 + 6)
    ip = g.taksit_yuku_grafigi(a, y, adlar, renkler)
    assert len(ip.metinler) == 7 and "Kredi" in ip.metinler[1]
    assert g.taksit_orani_grafigi(b, y) is not None
    aylar = list(range(OCA27 - 1, OCA27 + 7))
    assert g.kalan_taksit_grafigi(c, aylar, kalan_borc_serisi(v, OCA27 - 1, OCA27 + 6), adlar, renkler) is not None
    durumlar = [taksit_durumu(t, date(2027, 2, 10)) for t in v.taksitler]
    ip = g.taksit_ilerleme_grafigi(d, durumlar)
    assert ip is not None and any("2 / 6" in m for m in ip.metinler)
    fig.savefig(tmp_path / "taksit.png")


def test_bos_veriyle_cizilir(tmp_path):
    v = Veri(baslangic_ay=OCA27)
    p = hesapla(v)
    fig = g.yeni_figur()
    a, b, c, d = fig.subplots(2, 2).flatten()
    assert g.borc_grafigi(a, p) is None
    assert g.kategori_grafigi(b, c, kategori_dagilimi(v, OCA27, OCA27), "Ocak") is None
    assert g.taksit_takvimi(d, [], OCA27) is None
    fig.savefig(tmp_path / "bos.png")


def test_kisa_tl():
    assert g._kisa_tl(1_500_000) == "1,5 Mn"
    assert g._kisa_tl(25_000) == "25 B"
    assert g._kisa_tl(-300) == "-300"
