"""'Alırsam ne olur?' ve 'Erken kapatma' ekranları. Hiçbiri kayıt yapmaz
(Alırsam ekranındaki 'Taksit olarak kaydet' düğmesine basılmadıkça)."""

from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.girdi import tamsayi_ayristir
from ...core.para import ayristir, bicimle
from ...core.senaryo import EN_AZ_KALAN, EN_YUKSEK_AYLIK, alirsam, erken_kapatma
from .. import grafikler as g
from .. import tema
from ..bilesenler import KULLANICI_HATALARI, AySecici, Baslik, Sutun, Tablo, yazi
from ..ekran import Ekran, GrafikAlani, etiket_eksi, tl
from .taksitler import KART_DISI


def _etiketli(ust, metin, widget_fn, sutun):
    ctk.CTkLabel(ust, text=metin, font=yazi(12), text_color=tema.YAZI_IKINCIL).grid(row=0, column=sutun, sticky="w",
                                                                                   padx=(0, 10))
    w = widget_fn(ust)
    w.grid(row=1, column=sutun, sticky="w", padx=(0, 10))
    return w


def _ay_farki_metni(eski: int | None, yeni: int | None) -> str:
    if eski is None and yeni is None:
        return "Borç yok"
    if eski is None:
        return f"Borç yok → {ayh.ad(yeni)}"
    if yeni is None:
        return f"{ayh.ad(eski)} → borç yok"
    fark = yeni - eski
    if fark == 0:
        return f"{ayh.ad(yeni)} (değişmez)"
    return f"{ayh.ad(eski)} → {ayh.ad(yeni)} ({'+' if fark > 0 else ''}{fark} ay)"


class AlirsamEkrani(Ekran):
    baslik = "Alırsam ne olur?"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Alırsam ne olur?", "Yeni bir taksitin aylara etkisini kaydetmeden görün.").pack(fill="x", pady=(0, 10))
        form = ctk.CTkFrame(self, fg_color=tema.KART_ZEMIN, corner_radius=10)
        form.pack(fill="x")
        ic = ctk.CTkFrame(form, fg_color="transparent")
        ic.pack(fill="x", padx=14, pady=12)
        self.ad = _etiketli(ic, "Ne alacaksınız?", lambda u: ctk.CTkEntry(u, width=180, placeholder_text="ör. Telefon"), 0)
        self.kart = _etiketli(ic, "Kart", lambda u: ctk.CTkOptionMenu(u, values=["—"], width=160), 1)
        self.aylik = _etiketli(ic, "Aylık tutar (₺)", lambda u: ctk.CTkEntry(u, width=120), 2)
        self.sayi = _etiketli(ic, "Taksit sayısı", lambda u: ctk.CTkEntry(u, width=80), 3)
        self.ilk = _etiketli(ic, "İlk ödeme ayı", lambda u: AySecici(u, ayh.ekstre_ayi(uyg.bugun())), 4)
        ctk.CTkButton(ic, text="Hesapla", width=100, command=self.hesapla).grid(row=1, column=5, padx=(6, 0))
        self.kaydet_d = ctk.CTkButton(ic, text="Taksit olarak kaydet", width=150, state="disabled",
                                      fg_color="transparent", text_color=tema.YAZI, border_width=1,
                                      border_color=tema.CIZGI, hover_color=tema.CIZGI, command=self.kaydet)
        self.kaydet_d.grid(row=1, column=6, padx=(8, 0))
        for w in (self.ad, self.aylik, self.sayi):
            w.bind("<Return>", lambda e: self.hesapla())

        self.sonuc = ctk.CTkLabel(self, text="Bilgileri girip Hesapla'ya basın.", font=yazi(14, True), justify="left")
        self.sonuc.pack(anchor="w", pady=(10, 0))
        self.uyari = ctk.CTkLabel(self, text="", font=yazi(13, True), text_color=tema.KRITIK, justify="left")
        self.uyari.pack(anchor="w", pady=(0, 6))
        alt = ctk.CTkFrame(self, fg_color="transparent")
        alt.pack(fill="both", expand=True)
        alt.grid_columnconfigure(0, weight=3)
        alt.grid_columnconfigure(1, weight=2)
        alt.grid_rowconfigure(0, weight=1)
        self.tablo = Tablo(alt, [Sutun("ay", "Ay", 105, esnek=True), Sutun("simdi", "Şimdi kalan", 95, "e", True),
                                 Sutun("yeni", "Alırsam", 95, "e", True), Sutun("fark", "Fark", 85, "e", True),
                                 Sutun("birikim", "Birikim", 100, "e", True)], yukseklik=14)
        self.tablo.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.fig = g.yeni_figur(5.5, 4)
        self.fig.set_layout_engine("constrained")
        self.ax = self.fig.add_subplot(111)
        self.grafik = GrafikAlani(alt, self.fig)
        self.grafik.grid(row=0, column=1, sticky="nsew")
        self._ip = None
        g.ipucu_bagla(self.grafik.canvas, self.ax, lambda: self._ip)
        self._son = None

    def yenile(self):
        self._kartlar = self.depo.kartlar()
        secenek = [k.ad for k in self._kartlar] + [KART_DISI]
        self.kart.configure(values=secenek)
        if self.kart.get() not in secenek:
            self.kart.set(secenek[0])
        if self._son:
            self.hesapla()

    def _girdiler(self):
        aylik = ayristir(self.aylik.get())
        sayi = tamsayi_ayristir(self.sayi.get(), en_az=1, ad="Taksit sayısı")
        kart_ad = self.kart.get()
        kart_id = next((k.id for k in self._kartlar if k.ad == kart_ad), None)
        return self.ad.get().strip() or "Yeni taksit", kart_id, aylik, sayi, self.ilk.deger()

    def hesapla(self):
        try:
            ad, kart_id, aylik, sayi, ilk = self._girdiler()
            k = alirsam(self.depo.veri(), ad, kart_id, aylik, sayi, ilk)
        except KULLANICI_HATALARI as e:
            self.sonuc.configure(text=str(e), text_color=tema.KRITIK)
            self.uyari.configure(text="")
            return
        self._son = (ad, kart_id, aylik, sayi, ilk)
        self.kaydet_d.configure(state="normal")
        acik = [s for s in k.yeni.satirlar if s.kalan < 0]
        son_m, son_y = k.mevcut.satirlar[-1], k.yeni.satirlar[-1]
        metin = (f"Borçsuz ay: {_ay_farki_metni(k.mevcut.borcsuz_ay, k.yeni.borcsuz_ay)}\n"
                 f"Toplam maliyet: {bicimle(aylik * sayi)}  ·  {ayh.ad(son_y.ay)} sonu birikim: "
                 f"{bicimle(son_m.birikim, kurussuz=True)} → {bicimle(son_y.birikim, kurussuz=True)}")
        self.sonuc.configure(text=metin, text_color=tema.YAZI)
        self.uyari.configure(text=f"Dikkat: {len(acik)} ayda açık veriyorsunuz (ilki {ayh.ad(acik[0].ay)}); "
                                  "açık birikimden düşer." if acik else "")

        bas = self.gecerli_ay()
        satirlar = []
        for a in k.aylar:
            if a < bas:
                continue
            m, y = k.mevcut.satir(a), k.yeni.satir(a)
            mk = m.kalan if m else 0
            satirlar.append((str(a), [ayh.ad(a), tl(mk), tl(y.kalan), tl(y.kalan - mk), tl(y.birikim)],
                             etiket_eksi(y.kalan)))
        self.tablo.doldur(satirlar)
        self.ax.clear()
        self._ip = g.karsilastirma_grafigi(self.ax, k.mevcut, k.yeni, alan="birikim", baslik="Birikim",
                                           etiket_mevcut="Şimdiki", etiket_yeni="Alırsam")
        self.grafik.ciz()

    def kaydet(self):
        if not self._son:
            return
        ad, kart_id, aylik, sayi, ilk = self._son
        if self.guvenli(lambda: self.depo.taksit_ekle(ad, kart_id, aylik, sayi, ilk)):
            self._son = None
            self.kaydet_d.configure(state="disabled")
            self.sonuc.configure(text=f"'{ad}' taksit olarak kaydedildi.", text_color=tema.IYI_YAZI)
            self.uyari.configure(text="")
            self.uyg.veri_degisti()


class ErkenKapatmaEkrani(Ekran):
    baslik = "Erken kapatma"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Erken kapatma", "Fazladan ödersem borç ne zaman biter? (Faiz dikkate alınmaz, kayıt yapılmaz.)"
               ).pack(fill="x", pady=(0, 10))
        form = ctk.CTkFrame(self, fg_color=tema.KART_ZEMIN, corner_radius=10)
        form.pack(fill="x")
        ic = ctk.CTkFrame(form, fg_color="transparent")
        ic.pack(fill="x", padx=14, pady=12)
        self.aylik = _etiketli(ic, "Her ay fazladan (₺)", lambda u: ctk.CTkEntry(u, width=120, placeholder_text="0"), 0)
        self.aylik_bas = _etiketli(ic, "Şu aydan itibaren", lambda u: AySecici(u, uyg.depo.baslangic_ay()), 1)
        self.tek = _etiketli(ic, "Tek sefer (₺)", lambda u: ctk.CTkEntry(u, width=120, placeholder_text="0"), 2)
        self.tek_ay = _etiketli(ic, "Tek sefer ayı", lambda u: AySecici(u, uyg.depo.baslangic_ay()), 3)
        self.strateji = _etiketli(ic, "Önce hangisi kapansın?", lambda u: ctk.CTkOptionMenu(
            u, values=["En az borcu kalan", "En yüksek aylık"], width=170), 4)
        ctk.CTkButton(ic, text="Hesapla", width=100, command=self.hesapla).grid(row=1, column=5, padx=(6, 0))
        for w in (self.aylik, self.tek):
            w.bind("<Return>", lambda e: self.hesapla())

        self.sonuc = ctk.CTkLabel(self, text="Fazladan ödeyebileceğiniz tutarı girip Hesapla'ya basın.",
                                  font=yazi(14, True), justify="left")
        self.sonuc.pack(anchor="w", pady=(10, 0))
        self.uyari = ctk.CTkLabel(self, text="", font=yazi(13, True), text_color=tema.KRITIK, justify="left")
        self.uyari.pack(anchor="w", pady=(0, 6))
        alt = ctk.CTkFrame(self, fg_color="transparent")
        alt.pack(fill="both", expand=True)
        alt.grid_columnconfigure(0, weight=3)
        alt.grid_columnconfigure(1, weight=2)
        alt.grid_rowconfigure(0, weight=1)
        self.tablo = Tablo(alt, [Sutun("ad", "Taksit", 130, esnek=True), Sutun("eski", "Şimdi biter", 115, esnek=True),
                                 Sutun("yeni", "Yeni biter", 115, esnek=True), Sutun("fark", "Erken", 70, "e", True)],
                           yukseklik=14)
        self.tablo.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.fig = g.yeni_figur(5.5, 4)
        self.fig.set_layout_engine("constrained")
        self.ax = self.fig.add_subplot(111)
        self.grafik = GrafikAlani(alt, self.fig)
        self.grafik.grid(row=0, column=1, sticky="nsew")
        self._ip = None
        g.ipucu_bagla(self.grafik.canvas, self.ax, lambda: self._ip)
        self._hesaplandi = False

    def yenile(self):
        if self._hesaplandi:
            self.hesapla()

    def hesapla(self):
        try:
            aylik = ayristir(self.aylik.get()) if self.aylik.get().strip() else 0
            tek = ayristir(self.tek.get()) if self.tek.get().strip() else 0
            strateji = EN_AZ_KALAN if self.strateji.get().startswith("En az") else EN_YUKSEK_AYLIK
            veri = self.depo.veri()
            s = erken_kapatma(veri, aylik_ekstra=aylik, ekstra_baslangic=self.aylik_bas.deger(), tek_sefer=tek,
                              tek_sefer_ay=self.tek_ay.deger() if tek else None, strateji=strateji)
        except KULLANICI_HATALARI as e:
            self.sonuc.configure(text=str(e), text_color=tema.KRITIK)
            self.uyari.configure(text="")
            return
        self._hesaplandi = True
        m, y = s.karsilastirma.mevcut, s.karsilastirma.yeni
        toplam_ek = sum(s.ek_odemeler.values())
        metin = f"Borçsuz ay: {_ay_farki_metni(m.borcsuz_ay, y.borcsuz_ay)}"
        if toplam_ek:
            metin += f"\nToplam fazladan ödeme: {bicimle(toplam_ek)}"
        acik = [x for x in y.satirlar if x.kalan < 0 and x.ay >= self.gecerli_ay()]
        self.sonuc.configure(text=metin, text_color=tema.YAZI)
        self.uyari.configure(text=f"Dikkat: bu planla {len(acik)} ayda açık veriyorsunuz (ilki {ayh.ad(acik[0].ay)})."
                             if acik else "")

        taksitler = {t.id: t for t in veri.taksitler}
        satirlar = []
        for tid, (eski, yeni) in sorted(s.kapanis.items(), key=lambda kv: (kv[1][1], kv[0])):
            t = taksitler[tid]
            if eski < veri.baslangic_ay:
                continue
            fark = eski - yeni
            satirlar.append((str(tid), [t.ad, ayh.ad(eski), ayh.ad(yeni), f"{fark} ay" if fark else "—"],
                             ("vurgu",) if fark else ()))
        self.tablo.doldur(satirlar)
        self.ax.clear()
        self._ip = g.karsilastirma_grafigi(self.ax, m, y, alan="kalan_borc", baslik="Kalan borç",
                                           etiket_mevcut="Şimdiki plan", etiket_yeni="Fazladan ödersem")
        self.grafik.ciz()
