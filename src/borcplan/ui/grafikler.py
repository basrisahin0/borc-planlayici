"""Matplotlib grafikleri. Her fonksiyon verilen eksene çizer ve fareyle
üzerine gelindiğinde gösterilecek metinleri döndürür.

Hesaplar kuruş (int) ile yapılır; yalnız çizim için TL'ye çevrilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import matplotlib
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from ..core import ay as ayh
from ..core.hesap import KategoriOzeti, Projeksiyon
from ..core.para import bicimle, yuzde
from ..core.taksit_analiz import AylikYuk, TaksitDurumu
from . import tema

matplotlib.rcParams.update({
    "font.family": [tema.YAZI_AILESI, "DejaVu Sans"],
    "font.size": 9,
    "axes.edgecolor": tema.CIZGI,
    "axes.labelcolor": tema.YAZI_IKINCIL,
    "xtick.color": tema.YAZI_IKINCIL,
    "ytick.color": tema.YAZI_IKINCIL,
    "axes.titlecolor": tema.YAZI,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 10,
})


def _tl(kurus: int) -> float:
    """Yalnız çizim için: kuruş -> TL (ekranda konum hesaplamak için)."""
    return kurus / 100


def _kisa_tl(deger: float, _pos=None) -> str:
    a = abs(deger)
    isaret = "-" if deger < 0 else ""
    if a >= 1_000_000:
        return f"{isaret}{a / 1_000_000:.1f} Mn".replace(".", ",")
    if a >= 1_000:
        return f"{isaret}{a / 1_000:.0f} B"
    return f"{isaret}{a:.0f}"


EKSEN_TL = FuncFormatter(_kisa_tl)


@dataclass
class Ipucu:
    """x konumlarına karşılık gelen açıklamalar (fare ile gösterilir)."""

    xler: list[float]
    metinler: list[str]
    yatay: bool = False  # True ise y konumlarına göre aranır (yatay çubuk)


def eksen_hazirla(ax: Axes, *, y_tl: bool = True, yatay: bool = False) -> None:
    ax.set_facecolor(tema.KART_ZEMIN)
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(length=0)
    if yatay:
        ax.grid(axis="x", color=tema.IZGARA, linewidth=0.8)
    else:
        ax.grid(axis="y", color=tema.IZGARA, linewidth=0.8)
    ax.set_axisbelow(True)
    if y_tl:
        (ax.xaxis if yatay else ax.yaxis).set_major_formatter(EKSEN_TL)


def _ay_etiketi(a: int, ilk: bool) -> str:
    y, m = ayh.yil_ay(a)
    kisa = ayh.AY_KISA[m - 1]
    return f"{kisa}\n{y}" if (ilk or m == 1) else kisa


def _ay_etiketleri(ax: Axes, aylar: list[int], *, baslangic_etiketi: str | None = None) -> None:
    n = len(aylar)
    adim = 1 if n <= 14 else 2 if n <= 28 else 3 if n <= 42 else 6
    konumlar = list(range(n))[::adim]
    etiketler = [_ay_etiketi(aylar[i], j == 0) for j, i in enumerate(konumlar)]
    if baslangic_etiketi:
        konumlar = [-1] + konumlar
        etiketler = [baslangic_etiketi] + etiketler
    ax.set_xticks(konumlar)
    ax.set_xticklabels(etiketler)


def bos_mesaj(ax: Axes, metin: str) -> None:
    ax.text(0.5, 0.5, metin, ha="center", va="center", transform=ax.transAxes,
            color=tema.YAZI_IKINCIL, fontsize=10)
    ax.set_xticks([])
    ax.set_yticks([])


# ---------------------------------------------------------------------------
def borc_grafigi(ax: Axes, p: Projeksiyon, baslik: str = "Kalan borç") -> Ipucu | None:
    eksen_hazirla(ax)
    ax.set_title(baslik)
    if p.baslangic_borcu == 0:
        bos_mesaj(ax, "Borç yok")
        return None
    # Borçsuz aydan sonra 2 ay göster, gerisini kes
    son = min(p.son_ay, (p.borcsuz_ay or p.son_ay) + 2)
    satirlar = [s for s in p.satirlar if s.ay <= son]
    xler = [-1] + list(range(len(satirlar)))
    yler = [p.baslangic_borcu] + [s.kalan_borc for s in satirlar]
    ax.fill_between(xler, [_tl(y) for y in yler], color=tema.SERI_1, alpha=0.10, linewidth=0)
    ax.plot(xler, [_tl(y) for y in yler], color=tema.SERI_1, linewidth=2, marker="o", markersize=4)
    _ay_etiketleri(ax, [s.ay for s in satirlar], baslangic_etiketi="Başta")
    ax.set_ylim(bottom=0)
    if p.borcsuz_ay is not None:
        i = p.borcsuz_ay - satirlar[0].ay
        ax.plot([i], [0], marker="o", markersize=9, color=tema.IYI, markeredgecolor=tema.KART_ZEMIN,
                markeredgewidth=2, zorder=5)
        ax.text(0.99, 0.97, f"● Borçsuz: {ayh.ad(p.borcsuz_ay)}", transform=ax.transAxes, ha="right", va="top",
                color=tema.IYI_YAZI, fontsize=9, fontweight="bold")
    ax.annotate(bicimle(p.baslangic_borcu, kurussuz=True), (-1, _tl(p.baslangic_borcu)), xytext=(6, 4),
                textcoords="offset points", color=tema.YAZI, fontsize=9)
    metinler = [f"Başlangıç borcu\n{bicimle(p.baslangic_borcu)}"] + [
        f"{ayh.ad(s.ay)} ödemesinden sonra\nKalan borç: {bicimle(s.kalan_borc)}" for s in satirlar
    ]
    return Ipucu(xler, metinler)


ODEME_TURLERI = [
    # (alan, etiket, renk) — yığılma sırası alttan üste
    ("taksit_odemesi", "Taksitler", tema.SERI_2),
    ("gundelik_harcama", "Harcamalar", tema.SERI_3),
    ("sabit_gider", "Sabit giderler", tema.SERI_4),
    ("devreden_borc", "Devreden borç", tema.SERI_5),
]


def nakit_grafigi(ax: Axes, p: Projeksiyon, ay_sayisi: int = 12, ilk_ay: int | None = None) -> Ipucu:
    """Gelir çubuğu + türlerine göre yığılmış ödeme çubuğu + kalan çizgisi."""
    eksen_hazirla(ax)
    ax.set_title("Gelir, ödemeler ve kalan")
    ilk = ilk_ay if ilk_ay is not None else p.ilk_ay
    satirlar = [s for s in p.satirlar if ilk <= s.ay < ilk + ay_sayisi]
    x = list(range(len(satirlar)))
    g = 0.36
    ax.bar([i - g / 2 - 0.02 for i in x], [_tl(s.gelir) for s in satirlar], width=g, color=tema.SERI_1,
           label="Gelir")
    alt = [0.0] * len(satirlar)
    for alan, etiket, renk in ODEME_TURLERI:
        degerler = [_tl(getattr(s, alan)) for s in satirlar]
        if not any(degerler):
            continue
        ax.bar([i + g / 2 + 0.02 for i in x], degerler, width=g, bottom=alt, color=renk, label=etiket,
               edgecolor=tema.KART_ZEMIN, linewidth=1)
        alt = [a + d for a, d in zip(alt, degerler)]
    ax.plot(x, [_tl(s.kalan) for s in satirlar], color=tema.YAZI, linewidth=2, marker="o", markersize=5,
            label="Kalan", zorder=4)
    for i, s in enumerate(satirlar):
        if s.kalan < 0:
            ax.plot([i], [_tl(s.kalan)], marker="o", markersize=8, color=tema.KRITIK, zorder=5)
    ax.axhline(0, color=tema.YAZI_IKINCIL, linewidth=0.8)
    _ay_etiketleri(ax, [s.ay for s in satirlar])
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=8)
    ax.margins(y=0.28)
    metinler = []
    for s in satirlar:
        parca = [f"{ayh.ad(s.ay)}", f"Gelir: {bicimle(s.gelir)}"]
        for alan, etiket, _ in ODEME_TURLERI:
            if getattr(s, alan):
                parca.append(f"  {etiket}: {bicimle(getattr(s, alan))}")
        parca.append(f"Toplam ödeme: {bicimle(s.odeme)}")
        parca.append(f"Kalan: {bicimle(s.kalan)}")
        metinler.append("\n".join(parca))
    return Ipucu([float(i) for i in x], metinler)


def birikim_grafigi(ax: Axes, p: Projeksiyon, ay_sayisi: int | None = None) -> Ipucu:
    eksen_hazirla(ax)
    ax.set_title("Birikim")
    satirlar = p.satirlar if ay_sayisi is None else p.satirlar[:ay_sayisi]
    x = list(range(len(satirlar)))
    y = [_tl(s.birikim) for s in satirlar]
    ax.plot(x, y, color=tema.SERI_1, linewidth=2)
    ax.fill_between(x, y, 0, where=[v >= 0 for v in y], interpolate=True, color=tema.SERI_1, alpha=0.15, linewidth=0)
    ax.fill_between(x, y, 0, where=[v < 0 for v in y], interpolate=True, color=tema.KRITIK, alpha=0.20, linewidth=0)
    ax.axhline(0, color=tema.YAZI_IKINCIL, linewidth=0.8)
    for i, s in enumerate(satirlar):
        if s.kalan < 0:
            ax.plot([i], [_tl(s.birikim)], marker="v", markersize=8, color=tema.KRITIK, zorder=5)
    acik_aylar = [s for s in satirlar if s.kalan < 0]
    if acik_aylar:
        en_kotu = min(acik_aylar, key=lambda s: s.kalan)
        i = satirlar.index(en_kotu)
        ax.annotate(f"{ayh.kisa(en_kotu.ay)}: {bicimle(en_kotu.kalan, kurussuz=True)} açık", (i, _tl(en_kotu.birikim)),
                    xytext=(0, -16), textcoords="offset points", ha="center", color=tema.KRITIK, fontsize=8)
    if satirlar:
        son = satirlar[-1]
        ax.annotate(bicimle(son.birikim, kurussuz=True), (len(satirlar) - 1, _tl(son.birikim)), xytext=(-4, 8),
                    textcoords="offset points", ha="right", color=tema.YAZI, fontsize=9, fontweight="bold")
    _ay_etiketleri(ax, [s.ay for s in satirlar])
    ax.margins(y=0.2)
    metinler = [
        f"{ayh.ad(s.ay)} sonu\nBirikim: {bicimle(s.birikim)}\nO ay: {'+' if s.kalan >= 0 else ''}{bicimle(s.kalan)}"
        for s in satirlar
    ]
    return Ipucu([float(i) for i in x], metinler)


def kategori_grafigi(ax: Axes, ax_oran: Axes, o: KategoriOzeti, donem: str, en_fazla: int = 8,
                     baslik: str = "Kategoriler") -> Ipucu | None:
    eksen_hazirla(ax, yatay=True)
    ax.set_title(f"{baslik} · {donem}")
    ax_oran.axis("off")
    if o.toplam == 0:
        bos_mesaj(ax, "Bu dönemde harcama yok")
        return None
    ogeler = list(o.kategoriler.items())
    if len(ogeler) > en_fazla:
        diger = sum(v for _, v in ogeler[en_fazla - 1:])
        ogeler = ogeler[: en_fazla - 1] + [("Diğer (kalanlar)", diger)]
    adlar = [k for k, _ in ogeler][::-1]
    degerler = [v for _, v in ogeler][::-1]
    toplam = o.toplam
    y = list(range(len(adlar)))
    ax.barh(y, [_tl(v) for v in degerler], height=0.6, color=tema.SERI_1)
    ax.set_yticks(y)
    ax.set_yticklabels(adlar, color=tema.YAZI)
    for i, v in enumerate(degerler):
        ax.annotate(f"%{yuzde(v, toplam)}", (_tl(v), i), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=8, color=tema.YAZI_IKINCIL)
    ax.margins(x=0.15)

    # Zorunlu / keyfi oranı: tek yığılmış çubuk
    z = yuzde(o.zorunlu, toplam)
    k = 100 - z
    ax_oran.set_xlim(0, 100)
    ax_oran.set_ylim(0, 1)
    ax_oran.barh([0.5], [z], height=0.5, color=tema.SERI_1, left=0)
    ax_oran.barh([0.5], [k], height=0.5, color=tema.SERI_2, left=z)
    if 0 < z < 100:
        ax_oran.axvline(z, color=tema.KART_ZEMIN, linewidth=2)
    ax_oran.text(0, 1.05, f"Zorunlu %{z}  ·  {bicimle(o.zorunlu, kurussuz=True)}", ha="left", va="bottom",
                 fontsize=9, color=tema.YAZI, transform=ax_oran.transAxes)
    ax_oran.text(1, 1.05, f"Keyfi %{k}  ·  {bicimle(o.keyfi, kurussuz=True)}", ha="right", va="bottom",
                 fontsize=9, color=tema.YAZI, transform=ax_oran.transAxes)
    metinler = [f"{a}\n{bicimle(v)} (%{yuzde(v, toplam)})" for a, v in zip(adlar, degerler)]
    return Ipucu([float(i) for i in y], metinler, yatay=True)


def karsilastirma_grafigi(ax: Axes, mevcut: Projeksiyon, yeni: Projeksiyon, *, alan: str, baslik: str,
                          etiket_mevcut: str = "Şimdiki", etiket_yeni: str = "Yeni") -> Ipucu:
    """İki projeksiyonun aynı alanını (birikim, kalan_borc, kalan) karşılaştırır."""
    eksen_hazirla(ax)
    ax.set_title(baslik)
    aylar = [s.ay for s in yeni.satirlar]
    x = list(range(len(aylar)))

    def deger(p: Projeksiyon, a: int) -> int:
        s = p.satir(a)
        if s is None:
            son = p.satirlar[-1]
            return getattr(son, alan) if alan != "kalan" else 0
        return getattr(s, alan)

    ym = [deger(mevcut, a) for a in aylar]
    yy = [deger(yeni, a) for a in aylar]
    ax.plot(x, [_tl(v) for v in ym], color=tema.SERI_1, linewidth=2, label=etiket_mevcut)
    ax.plot(x, [_tl(v) for v in yy], color=tema.SERI_2, linewidth=2, label=etiket_yeni, linestyle="--")
    ax.axhline(0, color=tema.YAZI_IKINCIL, linewidth=0.8)
    _ay_etiketleri(ax, aylar)
    ax.legend(loc="best", frameon=False, fontsize=8)
    metinler = [
        f"{ayh.ad(a)}\n{etiket_mevcut}: {bicimle(m)}\n{etiket_yeni}: {bicimle(y)}\nFark: {bicimle(y - m)}"
        for a, m, y in zip(aylar, ym, yy)
    ]
    return Ipucu([float(i) for i in x], metinler)


def taksit_takvimi(ax: Axes, satirlar: list[tuple[str, int, int, str]], bugun_ay: int) -> Ipucu | None:
    """Gantt: (ad, ilk_ay, son_ay, alt yazı) listesi."""
    eksen_hazirla(ax, y_tl=False)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=tema.IZGARA, linewidth=0.8)
    if not satirlar:
        bos_mesaj(ax, "Taksit yok")
        return None
    bas = min(r[1] for r in satirlar)
    son = max(r[2] for r in satirlar)
    y = list(range(len(satirlar)))[::-1]
    for yi, (ad, ilk, sn, alt) in zip(y, satirlar):
        ax.barh(yi, sn - ilk + 1, left=ilk - bas - 0.45, height=0.55, color=tema.SERI_1)
        ax.annotate(alt, (sn - bas + 0.55, yi), xytext=(4, 0), textcoords="offset points", va="center",
                    fontsize=8, color=tema.YAZI_IKINCIL)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in satirlar], color=tema.YAZI)
    aylar = list(range(bas, son + 1))
    _ay_etiketleri(ax, aylar)
    ax.xaxis.tick_top()
    if bas <= bugun_ay <= son:
        ax.axvline(bugun_ay - bas, color=tema.KRITIK, linewidth=1, linestyle=":")
    ax.set_xlim(-0.8, len(aylar) + 2.5)
    metinler = [f"{r[0]}\n{ayh.ad(r[1])} – {ayh.ad(r[2])}\n{r[3]}" for r in satirlar]
    return Ipucu([float(v) for v in y], metinler, yatay=True)


# ---- taksit grafikleri ------------------------------------------------------
def _yuzde_eksen(deger: float, _pos=None) -> str:
    return f"%{deger:.0f}"


def taksit_yuku_grafigi(ax: Axes, y: AylikYuk, adlar: dict, renkler: dict) -> Ipucu | None:
    """Aylık taksit yükü: karta göre yığılmış çubuk."""
    eksen_hazirla(ax)
    ax.set_title("Aylık taksit yükü")
    if not y.gruplar:
        bos_mesaj(ax, "Taksit yok")
        return None
    x = list(range(len(y.aylar)))
    alt = [0.0] * len(x)
    sira = [g for g in adlar if g in y.gruplar] + [g for g in y.gruplar if g not in adlar]
    for g in sira:
        d = [_tl(v) for v in y.tutarlar[g]]
        ax.bar(x, d, width=0.62, bottom=alt, color=renkler[g], label=adlar[g], edgecolor=tema.KART_ZEMIN,
               linewidth=1)
        alt = [a + b for a, b in zip(alt, d)]
    _ay_etiketleri(ax, y.aylar)
    if len(y.gruplar) > 1:
        h, e = ax.get_legend_handles_labels()
        ax.legend(h[::-1], e[::-1], loc="upper right", frameon=False, fontsize=8)  # yığınla aynı sıra
    # İlk ay ve en yüksek ay değerini yaz
    for i in sorted({0, max(range(len(x)), key=y.toplam)}):
        if y.toplam(i):
            ax.annotate(bicimle(y.toplam(i), kurussuz=True), (i, _tl(y.toplam(i))), xytext=(0, 4),
                        textcoords="offset points", ha="center", fontsize=8, color=tema.YAZI)
    ax.margins(y=0.15)
    metinler = []
    for i, a in enumerate(y.aylar):
        satir = [ayh.ad(a), f"Toplam: {bicimle(y.toplam(i))}"]
        oran = y.oran(i)
        if oran is not None:
            satir.append(f"Gelirin %{oran}'i")
        satir += [f"  {ad}: {bicimle(t, kurussuz=True)}" for ad, t in y.kalemler[i][:8]]
        if len(y.kalemler[i]) > 8:
            satir.append(f"  … ve {len(y.kalemler[i]) - 8} taksit daha")
        metinler.append("\n".join(satir))
    return Ipucu([float(i) for i in x], metinler)


def taksit_orani_grafigi(ax: Axes, y: AylikYuk) -> Ipucu | None:
    """Taksitlerin gelire oranı (yüzde)."""
    eksen_hazirla(ax, y_tl=False)
    ax.yaxis.set_major_formatter(FuncFormatter(_yuzde_eksen))
    ax.set_title("Taksitler gelirinizin yüzde kaçı?")
    oranlar = [y.oran(i) for i in range(len(y.aylar))]
    if not any(oranlar):
        bos_mesaj(ax, "Gelir ya da taksit girilmemiş")
        return None
    x = list(range(len(y.aylar)))
    ax.bar(x, [o or 0 for o in oranlar], width=0.62, color=tema.SERI_2)
    for i, o in enumerate(oranlar):
        if o:
            ax.annotate(f"%{o}", (i, o), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8,
                        color=tema.YAZI)
    _ay_etiketleri(ax, y.aylar)
    ax.set_ylim(0, max(o or 0 for o in oranlar) * 1.25 + 1)
    metinler = [
        f"{ayh.ad(a)}\nTaksit: {bicimle(y.toplam(i))}\nGelir: {bicimle(y.gelirler[i])}"
        + (f"\nOran: %{oranlar[i]}" if oranlar[i] is not None else "")
        for i, a in enumerate(y.aylar)
    ]
    return Ipucu([float(i) for i in x], metinler)


def kalan_taksit_grafigi(ax: Axes, aylar: list[int], seri: dict, adlar: dict, renkler: dict) -> Ipucu | None:
    """Kalan taksit borcu (her ayın ödemesinden sonra), karta göre yığılmış alan."""
    eksen_hazirla(ax)
    ax.set_title("Kalan taksit borcu")
    gruplar = [g for g in adlar if g in seri]
    if not gruplar:
        bos_mesaj(ax, "Taksit borcu yok")
        return None
    x = list(range(len(aylar)))
    katmanlar = [[_tl(v) for v in seri[g]] for g in gruplar]
    ax.stackplot(x, katmanlar, colors=[renkler[g] for g in gruplar], labels=[adlar[g] for g in gruplar],
                 alpha=0.85, edgecolor=tema.KART_ZEMIN, linewidth=1)
    toplamlar = [sum(seri[g][i] for g in gruplar) for i in range(len(aylar))]
    _ay_etiketleri(ax, aylar)
    ax.set_ylim(bottom=0)
    ax.annotate(bicimle(toplamlar[0], kurussuz=True), (0, _tl(toplamlar[0])), xytext=(4, 4),
                textcoords="offset points", fontsize=9, color=tema.YAZI)
    if len(gruplar) > 1:
        h, e = ax.get_legend_handles_labels()
        ax.legend(h[::-1], e[::-1], loc="upper right", frameon=False, fontsize=8)
    metinler = []
    for i, a in enumerate(aylar):
        bas = f"{ayh.ad(a)} ödemesinden sonra"
        satir = [bas, f"Toplam: {bicimle(toplamlar[i])}"]
        satir += [f"  {adlar[g]}: {bicimle(seri[g][i], kurussuz=True)}" for g in gruplar if seri[g][i]]
        metinler.append("\n".join(satir))
    return Ipucu([float(v) for v in x], metinler)


def taksit_ilerleme_grafigi(ax: Axes, durumlar: list[TaksitDurumu], en_fazla: int = 10) -> Ipucu | None:
    """Her taksit için ödenen / kalan çubuğu (kalan tutarı en büyük olan üstte)."""
    eksen_hazirla(ax, y_tl=False, yatay=True)
    ax.grid(False)
    ax.set_title("Taksitlerin ilerlemesi")
    aktif = sorted([d for d in durumlar if not d.bitti], key=lambda d: (-d.kalan_tutar, d.taksit.ad))
    if not aktif:
        bos_mesaj(ax, "Süren taksit yok")
        return None
    gosterilen = aktif[:en_fazla]
    gosterilen = gosterilen[::-1]
    yler = list(range(len(gosterilen)))
    odenen = [d.odenen / d.taksit.sayi * 100 for d in gosterilen]
    kalan = [100 - o for o in odenen]
    ax.barh(yler, odenen, height=0.55, color=tema.SERI_1_ACIK, label="Ödenen")
    ax.barh(yler, kalan, left=odenen, height=0.55, color=tema.SERI_1, label="Kalan",
            edgecolor=tema.KART_ZEMIN, linewidth=1)
    ax.set_yticks(yler)
    ax.set_yticklabels([d.taksit.ad for d in gosterilen], color=tema.YAZI)
    ax.set_xlim(0, 160)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    for yi, d in zip(yler, gosterilen):
        ax.annotate(f"{d.odenen}/{d.taksit.sayi} · {bicimle(d.kalan_tutar, kurussuz=True)} kaldı", (100, yi),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=tema.YAZI_IKINCIL)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=8, ncol=2)
    if len(aktif) > en_fazla:
        ax.text(0, -0.9, f"+ {len(aktif) - en_fazla} taksit daha (listede)", fontsize=8, color=tema.YAZI_IKINCIL)
    metinler = [
        f"{d.taksit.ad}\n{d.odenen} / {d.taksit.sayi} taksit ödendi\nAylık: {bicimle(d.taksit.aylik)}\n"
        f"Kalan: {bicimle(d.kalan_tutar)}\nSon ödeme: {ayh.ad(d.taksit.son_ay)}"
        for d in gosterilen
    ]
    return Ipucu([float(v) for v in yler], metinler, yatay=True)


# ---------------------------------------------------------------------------
def ipucu_bagla(canvas, ax: Axes, ipucu_al: Callable[[], Ipucu | None]) -> None:
    """Fare grafiğin üzerindeyken en yakın noktanın açıklamasını gösterir.

    Eksen yeniden çizilince (ax.clear) kutu ve çizgi kendiliğinden yeniden kurulur.
    """
    durum: dict = {"kutu": None, "cizgi": None}

    def hazirla():
        if durum["kutu"] is None or durum["kutu"] not in ax.texts:
            k = ax.annotate("", xy=(0, 0), xytext=(12, 12), textcoords="offset points",
                            bbox=dict(boxstyle="round,pad=0.5", fc=tema.KART_ZEMIN, ec=tema.CIZGI),
                            fontsize=9, color=tema.YAZI, zorder=10, annotation_clip=False)
            k.set_visible(False)
            durum["kutu"] = k
        if durum["cizgi"] is None or durum["cizgi"] not in ax.lines:
            durum["cizgi"] = ax.axvline(0, color=tema.YAZI_IKINCIL, linewidth=0.8, alpha=0.6, visible=False)
        return durum["kutu"], durum["cizgi"]

    def gizle():
        k, c = durum["kutu"], durum["cizgi"]
        degisti = False
        for a in (k, c):
            if a is not None and a.get_visible():
                a.set_visible(False)
                degisti = True
        if degisti:
            canvas.draw_idle()

    def hareket(olay):
        ip = ipucu_al()
        if ip is None or olay.inaxes is not ax or not ip.xler:
            gizle()
            return
        konum = olay.ydata if ip.yatay else olay.xdata
        i = min(range(len(ip.xler)), key=lambda j: abs(ip.xler[j] - konum))
        if abs(ip.xler[i] - konum) > 0.6:
            gizle()
            return
        kutu, cizgi = hazirla()
        kutu.set_text(ip.metinler[i])
        kutu.xy = (olay.xdata, olay.ydata)
        x0, x1 = ax.get_xlim()
        sag = (olay.xdata - x0) > (x1 - x0) * 0.6
        kutu.set_position((-12, 12) if sag else (12, 12))
        kutu.set_horizontalalignment("right" if sag else "left")
        kutu.set_visible(True)
        if not ip.yatay:
            cizgi.set_xdata([ip.xler[i], ip.xler[i]])
            cizgi.set_visible(True)
        canvas.draw_idle()

    canvas.mpl_connect("motion_notify_event", hareket)
    canvas.mpl_connect("figure_leave_event", lambda e: gizle())


def yeni_figur(genislik: float = 6, yukseklik: float = 3.2) -> Figure:
    fig = Figure(figsize=(genislik, yukseklik), dpi=100, facecolor=tema.KART_ZEMIN)
    return fig
