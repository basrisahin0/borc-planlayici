from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.hesap import hesapla, kategori_dagilimi
from ...core.para import bicimle
from .. import grafikler as g
from .. import tema
from ..bilesenler import Baslik, OzetKutusu
from ..ekran import Ekran, GrafikAlani

DONEMLER = ["Bu ay", "Son 3 ay", "Son 12 ay"]


class OzetEkrani(Ekran):
    baslik = "Özet"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        self.ust = Baslik(self, "Özet", "")
        self.ust.pack(fill="x", pady=(0, 10))
        self.donem = ctk.CTkSegmentedButton(self.ust.sag, values=DONEMLER, command=lambda _: self.yenile(),
                                            selected_color=tema.VURGU)
        self.donem.set(DONEMLER[0])
        ctk.CTkLabel(self.ust.sag, text="Kategori dönemi", text_color=tema.YAZI_IKINCIL).pack(side="left", padx=(0, 6))
        self.donem.pack(side="left")

        kutular = ctk.CTkFrame(self, fg_color="transparent")
        kutular.pack(fill="x", pady=(0, 10))
        self.k_kalan = OzetKutusu(kutular, "Bu ay elinizde kalan")
        self.k_odeme = OzetKutusu(kutular, "Bu ayın ödemesi")
        self.k_borc = OzetKutusu(kutular, "Kalan borç")
        self.k_birikim = OzetKutusu(kutular, "Birikim")
        for i, k in enumerate((self.k_kalan, self.k_odeme, self.k_borc, self.k_birikim)):
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            kutular.grid_columnconfigure(i, weight=1, uniform="k")

        self.fig = g.yeni_figur(11, 6.2)
        self.fig.set_layout_engine("constrained", h_pad=0.08, w_pad=0.08, hspace=0.06, wspace=0.04)
        izgara = self.fig.add_gridspec(2, 2)
        self.ax_borc = self.fig.add_subplot(izgara[0, 0])
        self.ax_nakit = self.fig.add_subplot(izgara[0, 1])
        self.ax_birikim = self.fig.add_subplot(izgara[1, 0])
        alt = izgara[1, 1].subgridspec(2, 1, height_ratios=[6, 1])
        self.ax_kat = self.fig.add_subplot(alt[0])
        self.ax_oran = self.fig.add_subplot(alt[1])
        self.grafik = GrafikAlani(self, self.fig)
        self.grafik.pack(fill="both", expand=True)
        self._ip: dict = {}
        for ad, ax in (("borc", self.ax_borc), ("nakit", self.ax_nakit), ("birikim", self.ax_birikim),
                       ("kat", self.ax_kat)):
            g.ipucu_bagla(self.grafik.canvas, ax, lambda ad=ad: self._ip.get(ad))

    def yenile(self):
        veri = self.depo.veri()
        p = hesapla(veri)
        bu_ay = self.gecerli_ay()
        s = p.satir(bu_ay) or p.satirlar[0]

        self.ust.etiket.configure(text=f"Özet · {ayh.ad(s.ay)}")
        self.k_kalan.ayarla(bicimle(s.kalan), f"Gelir {bicimle(s.gelir, kurussuz=True)}\n− Ödeme "
                            f"{bicimle(s.odeme, kurussuz=True)}", tema.KRITIK if s.kalan < 0 else None)
        k = lambda v: bicimle(v, kurussuz=True)  # noqa: E731
        parcalar = [f"Taksit {k(s.taksit_odemesi)}", f"Harcama {k(s.gundelik_harcama)}",
                    f"Sabit {k(s.sabit_gider)}"]
        if s.devreden_borc:
            parcalar.append(f"Devreden {k(s.devreden_borc)}")
        self.k_odeme.ayarla(bicimle(s.odeme), " · ".join(parcalar[:2]) + "\n" + " · ".join(parcalar[2:]))
        if p.borcsuz_ay is None:
            self.k_borc.ayarla("Borç yok", "", tema.IYI_YAZI)
        else:
            onceki = p.satir(bu_ay - 1)
            borc_simdi = onceki.kalan_borc if onceki else p.baslangic_borcu
            kac = p.borcsuz_ay - bu_ay + 1
            self.k_borc.ayarla(bicimle(borc_simdi),
                               f"Borçsuz: {ayh.ad(p.borcsuz_ay)}" + (f" ({kac} ödeme kaldı)" if kac > 0 else "")
                               + f"\nBu ayın ödemesinden sonra: {k(s.kalan_borc)}")
        yil_sonu = p.satir(s.ay + 11) or p.satirlar[-1]
        self.k_birikim.ayarla(bicimle(s.birikim), f"Bu ay sonu\n{ayh.ad(yil_sonu.ay)} sonunda: {bicimle(yil_sonu.birikim, kurussuz=True)}",
                              tema.KRITIK if s.birikim < 0 else None)

        for ax in (self.ax_borc, self.ax_nakit, self.ax_birikim, self.ax_kat, self.ax_oran):
            ax.clear()
        self._ip["borc"] = g.borc_grafigi(self.ax_borc, p, "Kalan borcun ay ay azalışı")
        self._ip["nakit"] = g.nakit_grafigi(self.ax_nakit, p, 12, ilk_ay=s.ay)
        self._ip["birikim"] = g.birikim_grafigi(self.ax_birikim, p, ay_sayisi=max(12, s.ay - p.ilk_ay + 12))

        secim = self.donem.get()
        takvim_ayi = ayh.gecerli_ay(self.bugun())
        geri = {"Bu ay": 0, "Son 3 ay": 2, "Son 12 ay": 11}[secim]
        ozet = kategori_dagilimi(veri, takvim_ayi - geri, takvim_ayi, sabit_dahil=False)
        donem_metni = ayh.ad(takvim_ayi) if geri == 0 else f"{ayh.kisa(takvim_ayi - geri)} – {ayh.kisa(takvim_ayi)}"
        self._ip["kat"] = g.kategori_grafigi(self.ax_kat, self.ax_oran, ozet, donem_metni,
                                              baslik="Gündelik harcamalar")
        self.grafik.ciz()
