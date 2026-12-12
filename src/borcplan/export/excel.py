"""Excel'e aktarma (openpyxl). Tutarlar Decimal olarak yazılır, float kullanılmaz."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..core import ay as ayh
from ..core.hesap import hesapla
from ..core.modeller import Veri

PARA_BICIMI = '#,##0.00 "₺";[Red]-#,##0.00 "₺"'
BASLIK_DOLGU = PatternFill("solid", fgColor="DDE6F0")


def _tl(kurus: int) -> Decimal:
    return Decimal(kurus) / Decimal(100)


def _sayfa(wb: Workbook, ad: str, basliklar: list[str], satirlar: list[list], para_sutunlari: set[int]):
    ws = wb.create_sheet(ad)
    ws.append(basliklar)
    for h in ws[1]:
        h.font = Font(bold=True)
        h.fill = BASLIK_DOLGU
        h.alignment = Alignment(horizontal="center")
    for s in satirlar:
        ws.append([_tl(v) if (i in para_sutunlari and isinstance(v, int)) else v for i, v in enumerate(s)])
    for i in para_sutunlari:
        harf = get_column_letter(i + 1)
        for hucre in ws[harf][1:]:
            hucre.number_format = PARA_BICIMI
    for i, b in enumerate(basliklar):
        genislik = max([len(str(b))] + [len(str(s[i])) for s in satirlar if i < len(s)] + [8])
        ws.column_dimensions[get_column_letter(i + 1)].width = min(genislik + 4, 40)
    ws.freeze_panes = "A2"
    return ws


def excele_aktar(veri: Veri, hedef: Path | str) -> Path:
    hedef = Path(hedef)
    p = hesapla(veri)
    kart_adi = {k.id: k.ad for k in veri.kartlar}

    wb = Workbook()
    wb.remove(wb.active)

    kart_idleri = [k.id for k in veri.kartlar]
    basliklar = ["Ay", "Gelir", "Taksitler", "Harcamalar", "Sabit giderler", "Devreden borç",
                 "Toplam ödeme", "Kalan", "Birikim", "Kalan borç"]
    satirlar = [
        [ayh.ad(s.ay), s.gelir, s.taksit_odemesi, s.gundelik_harcama, s.sabit_gider, s.devreden_borc,
         s.odeme, s.kalan, s.birikim, s.kalan_borc]
        for s in p.satirlar
    ]
    _sayfa(wb, "Ödeme Planı", basliklar, satirlar, set(range(1, len(basliklar))))

    basliklar = ["Ay"] + [f"{kart_adi[k]} ekstresi" for k in kart_idleri] + [
        "Kart dışı taksit", "Kart dışı gider", "Nakit harcama", "Toplam ödeme"]
    satirlar = [
        [ayh.ad(s.ay)] + [s.kart_ekstreleri.get(k, 0) for k in kart_idleri]
        + [s.kart_disi_taksit, s.kart_disi_gider, s.nakit_harcama, s.odeme]
        for s in p.satirlar
    ]
    _sayfa(wb, "Kartlara Göre", basliklar, satirlar, set(range(1, len(basliklar))))

    _sayfa(wb, "Kartlar", ["Kart", "Başlangıç borcu"],
           [[k.ad, k.baslangic_borcu] for k in veri.kartlar], {1})
    _sayfa(wb, "Taksitler", ["Ad", "Kart", "Aylık", "Kalan sayı", "İlk ödeme", "Son ödeme", "Toplam"],
           [[t.ad, kart_adi.get(t.kart_id, "Kart dışı"), t.aylik, t.sayi, ayh.ad(t.ilk_ay), ayh.ad(t.son_ay), t.toplam]
            for t in veri.taksitler], {2, 6})
    _sayfa(wb, "Harcamalar", ["Tarih", "Tutar", "Kategori", "Kart", "Not", "Tür", "Ekstre"],
           [[h.tarih.strftime("%d.%m.%Y"), h.tutar, h.kategori, kart_adi.get(h.kart_id, "Nakit"), h.notu,
             "Zorunlu" if h.zorunlu else "Keyfi",
             ayh.ad(ayh.ekstre_ayi(h.tarih)) if h.kart_id is not None else "-"]
            for h in veri.harcamalar], {1})
    _sayfa(wb, "Maaş", ["Geçerli ay", "Tutar"],
           [[ayh.ad(m.gecerli_ay), m.tutar] for m in veri.maaslar], {1})
    _sayfa(wb, "Gelir-Gider", ["Tür", "Ad", "Tutar", "Başlangıç", "Tekrarlı", "Bitiş", "Kategori"],
           [["Ek gelir" if k.tur == "gelir" else "Kart dışı gider", k.ad, k.tutar, ayh.ad(k.baslangic_ay),
             "Evet" if k.tekrarli else "Hayır",
             (ayh.ad(k.bitis_ay) if k.bitis_ay is not None else "Süresiz") if k.tekrarli else "-",
             k.kategori] for k in veri.kalemler], {2})

    hedef.parent.mkdir(parents=True, exist_ok=True)
    wb.save(hedef)
    return hedef
