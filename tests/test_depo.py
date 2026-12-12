import sqlite3
from datetime import date

import pytest

from borcplan.core import ay as ayh
from borcplan.core.modeller import Kalem, Kart, Taksit
from borcplan.data import konum
from borcplan.data.depo import SEMA_SURUMU, Depo, DepoHatasi
from borcplan.data.yedek import geri_yukle, yedek_al, yedek_dogrula
from borcplan.export.excel import excele_aktar

OCA27 = ayh.ay(2027, 1)


@pytest.fixture
def depo(tmp_path):
    d = Depo(tmp_path / "test.db", yedek_dizini=tmp_path / "yedekler")
    yield d
    d.kapat()


def test_konum_ortam_degiskeni(tmp_path):
    assert konum.db_yolu().parent == tmp_path / "veri"


def test_ilk_acilis(depo):
    assert depo.baslangic_ay() == OCA27
    assert "Market" in depo.kategoriler()
    assert depo.baglanti.execute("PRAGMA user_version").fetchone()[0] == SEMA_SURUMU


def test_kart_crud(depo):
    kid = depo.kart_ekle("Kart A", 150_000)
    with pytest.raises(DepoHatasi):
        depo.kart_ekle("Kart A")
    with pytest.raises(DepoHatasi):
        depo.kart_ekle("  ")
    depo.kart_guncelle(Kart(kid, "Kart A2", 200_000))
    assert depo.kartlar() == [Kart(kid, "Kart A2", 200_000)]
    depo.taksit_ekle("T", kid, 10_000, 3, OCA27)
    with pytest.raises(DepoHatasi):
        depo.kart_sil(kid)
    for t in depo.taksitler():
        depo.taksit_sil(t.id)
    depo.kart_sil(kid)
    assert depo.kartlar() == []


def test_taksit_crud(depo):
    kid = depo.kart_ekle("A")
    tid = depo.taksit_ekle("Telefon", kid, 250_000, 12, OCA27 + 1)
    kredi = depo.taksit_ekle("Kredi", None, 500_000, 6, OCA27)
    t = {x.id: x for x in depo.taksitler()}
    assert t[tid] == Taksit(tid, "Telefon", kid, 250_000, 12, OCA27 + 1)
    assert t[kredi].kart_id is None
    depo.taksit_guncelle(Taksit(tid, "Telefon", kid, 250_000, 11, OCA27 + 2))
    assert {x.id: x for x in depo.taksitler()}[tid].sayi == 11
    with pytest.raises(DepoHatasi):
        depo.taksit_ekle("X", kid, 0, 3, OCA27)
    with pytest.raises(DepoHatasi):
        depo.taksit_ekle("X", kid, 100, 0, OCA27)


def test_harcama_crud(depo):
    kid = depo.kart_ekle("A")
    hid = depo.harcama_ekle(date(2027, 1, 5), 12_345, "Market", kid, "ekmek", True)
    depo.harcama_ekle(date(2027, 1, 6), 500, "Yemek", None, "", False)
    h = depo.harcamalar()
    assert len(h) == 2 and h[0].tarih == date(2027, 1, 6)  # en yeni üstte
    assert h[0].kart_id is None and h[0].zorunlu is False
    eski = next(x for x in h if x.id == hid)
    from dataclasses import replace

    depo.harcama_guncelle(replace(eski, tutar=999))
    assert next(x for x in depo.harcamalar() if x.id == hid).tutar == 999
    depo.harcama_sil(hid)
    assert len(depo.harcamalar()) == 1
    with pytest.raises(DepoHatasi):
        depo.harcama_ekle(date(2027, 1, 5), 0, "Market", kid)


def test_maas_ve_kalem(depo):
    depo.maas_ekle(3_000_000, OCA27)
    depo.maas_ekle(3_600_000, OCA27 + 6)
    assert [m.tutar for m in depo.maaslar()] == [3_000_000, 3_600_000]
    kid = depo.kalem_ekle(Kalem(0, "gider", "Kira", 800_000, OCA27, True, None, "Ev", True))
    depo.kalem_ekle(Kalem(0, "gelir", "İkramiye", 100_000, OCA27 + 3))
    assert len(depo.kalemler("gider")) == 1 and len(depo.kalemler("gelir")) == 1
    k = depo.kalemler("gider")[0]
    assert k.id == kid and k.tekrarli and k.bitis_ay is None
    with pytest.raises(DepoHatasi):
        depo.kalem_ekle(Kalem(0, "gider", "X", 100, OCA27 + 2, True, OCA27))
    # Tek seferlikte bitiş ayı saklanmaz
    tid = depo.kalem_ekle(Kalem(0, "gider", "Tek", 100, OCA27, False, OCA27 + 5))
    assert next(x for x in depo.kalemler() if x.id == tid).bitis_ay is None


def test_veri_ve_ayar(depo):
    depo.ayar_yaz("son_kart", "3")
    assert depo.ayar("son_kart") == "3"
    depo.ayar_yaz("son_kart", "4")
    assert depo.ayar("son_kart") == "4"
    assert depo.ayar("yok", "x") == "x"
    v = depo.veri()
    assert v.baslangic_ay == OCA27


def test_yedek_ve_geri_yukle(depo, tmp_path):
    depo.kart_ekle("Önce")
    yedek = yedek_al(depo, tmp_path / "y" / "yedek.db")
    yedek_dogrula(yedek)
    depo.kart_ekle("Sonra")
    yeni = geri_yukle(depo, yedek)
    try:
        assert [k.ad for k in yeni.kartlar()] == ["Önce"]
        # Geri yüklemeden önceki hali otomatik yedeklendi
        assert any(p.name.startswith("geri-yukleme-oncesi") for p in (tmp_path / "yedekler").iterdir())
    finally:
        yeni.kapat()


def test_gecersiz_yedek(tmp_path):
    bozuk = tmp_path / "bozuk.db"
    bozuk.write_bytes(b"bu bir veritabani degil" * 100)
    with pytest.raises(DepoHatasi):
        yedek_dogrula(bozuk)
    baska = tmp_path / "baska.db"
    sqlite3.connect(baska).execute("CREATE TABLE x(a)").connection.close()
    with pytest.raises(DepoHatasi):
        yedek_dogrula(baska)
    with pytest.raises(DepoHatasi):
        yedek_dogrula(tmp_path / "yok.db")


def test_daha_yeni_sema_reddedilir(tmp_path):
    yol = tmp_path / "yeni.db"
    b = sqlite3.connect(yol)
    b.execute(f"PRAGMA user_version = {SEMA_SURUMU + 1}")
    b.close()
    with pytest.raises(DepoHatasi):
        Depo(yol)


def test_goc_eski_veriyi_korur(tmp_path, monkeypatch):
    """Yeni bir şema adımı eklendiğinde eski veriler yerinde kalır ve önce yedek alınır."""
    from borcplan.data import depo as depo_mod

    yol = tmp_path / "goc.db"
    d = Depo(yol, yedek_dizini=tmp_path / "yedekler")
    d.kart_ekle("Eski kart", 1234)
    d.kapat()

    yeni_gocler = depo_mod.GOCLER + ["ALTER TABLE kartlar ADD COLUMN renk TEXT NOT NULL DEFAULT '';"]
    monkeypatch.setattr(depo_mod, "GOCLER", yeni_gocler)
    monkeypatch.setattr(depo_mod, "SEMA_SURUMU", len(yeni_gocler))
    d2 = depo_mod.Depo(yol, yedek_dizini=tmp_path / "yedekler")
    try:
        assert [k.ad for k in d2.kartlar()] == ["Eski kart"]
        assert d2.baglanti.execute("PRAGMA user_version").fetchone()[0] == len(yeni_gocler)
        assert any(p.name.startswith("otomatik-sema1") for p in (tmp_path / "yedekler").iterdir())
    finally:
        d2.kapat()


def test_excel(depo, tmp_path):
    from openpyxl import load_workbook

    kid = depo.kart_ekle("A", 100_050)
    depo.taksit_ekle("T", kid, 25_000, 2, OCA27)
    depo.maas_ekle(3_000_000, OCA27)
    depo.harcama_ekle(date(2027, 1, 3), 1_999, "Market", kid)
    yol = excele_aktar(depo.veri(), tmp_path / "rapor.xlsx")
    wb = load_workbook(yol)
    assert wb.sheetnames == ["Ödeme Planı", "Kartlara Göre", "Kartlar", "Taksitler", "Harcamalar", "Maaş",
                             "Gelir-Gider"]
    ws = wb["Ödeme Planı"]
    assert ws["A2"].value == "Ocak 2027"
    assert str(ws["B2"].value) == "30000"
    assert ws["C1"].value == "Taksitler" and str(ws["C2"].value) == "250"
    assert str(ws["D3"].value) == "19.99"  # 3 Ocak harcaması Şubat ekstresinde
    assert str(ws["F2"].value) == "1000.5"
    assert str(wb["Kartlar"]["B2"].value) == "1000.5"
