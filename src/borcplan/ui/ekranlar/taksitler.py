from __future__ import annotations

from collections import defaultdict

import customtkinter as ctk

from ...core import ay as ayh
from ...core.girdi import GirdiHatasi, tarih_ayristir
from ...core.modeller import Taksit
from ...core.taksit_analiz import aylik_yuk, kalan_borc_serisi, taksit_durumu, taksit_ozeti
from ...core.para import bicimle
from .. import grafikler as g
from .. import tema
from ..bilesenler import Alan, Baslik, FormPenceresi, OzetKutusu, Sutun, Tablo, yazi
from ..ekran import Ekran, GrafikAlani, ListeBolumu, tl

KART_DISI = "Kart dışı (kredi vb.)"


def kart_secenekleri(kartlar, bos_etiket=KART_DISI):
    return [(k.ad, k.id) for k in kartlar] + [(bos_etiket, None)]


def taksit_formu(ekran: Ekran, taksit: Taksit | None, *, kaydet_ek=None):
    """Taksit ekle/düzenle formu. Alış tarihi girilirse ilk ödeme ayı kendiliğinden bulunur."""
    depo = ekran.depo
    kartlar = depo.kartlar()
    varsayilan_ilk = taksit.ilk_ay if taksit else ayh.ekstre_ayi(ekran.bugun())
    alanlar = [
        Alan("ad", "Ad", "metin", taksit.ad if taksit else ""),
        Alan("kart", "Kart", "secim", taksit.kart_id if taksit else (kartlar[0].id if kartlar else None),
             kart_secenekleri(kartlar)),
        Alan("aylik", "Aylık tutar (₺)", "tutar", taksit.aylik if taksit else None),
        Alan("sayi", "Kalan taksit sayısı", "sayi", taksit.sayi if taksit else None,
             ipucu="İlk ödeme ayı dahil, kaç ödeme kaldı."),
        Alan("alis", "Alış tarihi (isteğe bağlı)", "metin", "",
             ipucu="Yazarsanız ilk ödeme ayı kendiliğinden bulunur: 2'si ve sonrası bir sonraki ayın 1'indeki ekstreye girer."),
        Alan("ilk", "İlk ödeme ayı", "ay", varsayilan_ilk),
    ]

    def degisince(form: FormPenceresi, anahtar: str):
        if anahtar == "alis" and form.ham("alis").strip():
            try:
                form.ham_yaz("ilk", ayh.ekstre_ayi(tarih_ayristir(form.ham("alis"), ekran.bugun())))
                form.hata.configure(text="")
            except GirdiHatasi as e:
                form.hata.configure(text=str(e))

    def kaydet(d):
        if d["alis"]:
            d["ilk"] = ayh.ekstre_ayi(tarih_ayristir(d["alis"], ekran.bugun()))
        if taksit:
            depo.taksit_guncelle(Taksit(taksit.id, d["ad"], d["kart"], d["aylik"], d["sayi"], d["ilk"]))
        else:
            depo.taksit_ekle(d["ad"], d["kart"], d["aylik"], d["sayi"], d["ilk"])
        if kaydet_ek:
            kaydet_ek()
        ekran.uyg.veri_degisti()

    FormPenceresi(ekran, "Taksiti düzenle" if taksit else "Yeni taksit", alanlar, kaydet,
                  degisince=degisince, bugun=ekran.bugun())


class TaksitlerEkrani(Ekran):
    baslik = "Taksitler"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Taksitler", "Kartlardaki ve kart dışındaki (kredi vb.) taksitler").pack(fill="x", pady=(0, 8))
        self.sekme = ctk.CTkTabview(self, fg_color=tema.ZEMIN, segmented_button_selected_color=tema.VURGU,
                                    command=self._sekme_degisti)
        self.sekme.pack(fill="both", expand=True)
        grafik_sekmesi = self.sekme.add("Grafikler")
        liste = self.sekme.add("Liste")
        takvim = self.sekme.add("Bitiş takvimi")
        self._grafikleri_kur(grafik_sekmesi)

        self.liste = ListeBolumu(
            liste,
            [Sutun("ad", "Ad", 220, esnek=True), Sutun("kart", "Kart", 150), Sutun("aylik", "Aylık", 120, "e"),
             Sutun("kalan", "Ödenen", 80, "e"), Sutun("ilk", "İlk ödeme", 120), Sutun("son", "Son ödeme", 120),
             Sutun("toplam", "Kalan toplam", 140, "e")],
            ekle=lambda: taksit_formu(self, None), duzenle=self.duzenle, sil=self.sil,
            silme_sorusu=lambda iid: "Bu taksit silinsin mi?",
        )
        self.liste.pack(fill="both", expand=True)

        # Takvim
        ust_kutu = ctk.CTkFrame(takvim, fg_color="transparent")
        ust_kutu.pack(fill="both", expand=True)
        self.fig = g.yeni_figur(8, 3.6)
        self.ax = self.fig.add_subplot(111)
        self.fig.set_layout_engine("constrained")
        self.grafik = GrafikAlani(ust_kutu, self.fig)
        self.grafik.pack(fill="both", expand=True)
        self._ipucu = None
        g.ipucu_bagla(self.grafik.canvas, self.ax, lambda: self._ipucu)
        ctk.CTkLabel(takvim, text="Ay ay biten taksitler ve boşalan tutar", font=yazi(13, True)).pack(anchor="w", pady=(10, 4))
        self.bitenler = Tablo(takvim, [Sutun("ay", "Ay", 140), Sutun("biten", "Son ödemesi yapılan", 420, esnek=True),
                                       Sutun("bosalan", "Ertesi ay boşalan", 190, "e")], yukseklik=6)
        self.bitenler.pack(fill="x")

    def _grafikleri_kur(self, ust):
        kutular = ctk.CTkFrame(ust, fg_color="transparent")
        kutular.pack(fill="x", pady=(0, 10))
        self.k_yuk = OzetKutusu(kutular, "Bu ayın taksitleri")
        self.k_kalan = OzetKutusu(kutular, "Kalan taksit borcu")
        self.k_aktif = OzetKutusu(kutular, "Süren taksit")
        self.k_son = OzetKutusu(kutular, "Taksitsiz kalacağınız ay")
        for i, k in enumerate((self.k_yuk, self.k_kalan, self.k_aktif, self.k_son)):
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            kutular.grid_columnconfigure(i, weight=1, uniform="k")

        self.g_fig = g.yeni_figur(11, 5.6)
        self.g_fig.set_layout_engine("constrained", h_pad=0.08, w_pad=0.08, hspace=0.08, wspace=0.05)
        a = self.g_fig.subplots(2, 2)
        self.ax_yuk, self.ax_oran, self.ax_kalan, self.ax_ilerleme = a[0][0], a[0][1], a[1][0], a[1][1]
        self.g_alan = GrafikAlani(ust, self.g_fig)
        self.g_alan.pack(fill="both", expand=True)
        self._g_ip: dict = {}
        for ad, ax in (("yuk", self.ax_yuk), ("oran", self.ax_oran), ("kalan", self.ax_kalan),
                       ("ilerleme", self.ax_ilerleme)):
            g.ipucu_bagla(self.g_alan.canvas, ax, lambda ad=ad: self._g_ip.get(ad))

    def _grafikleri_ciz(self):
        veri = self.depo.veri()
        bugun = self.bugun()
        bu_ay = self.gecerli_ay()
        o = taksit_ozeti(veri, bu_ay, bugun)
        k = lambda v: bicimle(v, kurussuz=True)  # noqa: E731
        self.k_yuk.ayarla(bicimle(o.bu_ay_yuku), (f"{ayh.ad(bu_ay)} · gelirin %{o.gelir_orani}'i"
                                                  if o.gelir_orani is not None else ayh.ad(bu_ay)))
        self.k_kalan.ayarla(bicimle(o.kalan_borc), "Ödenmemiş bütün taksitler")
        self.k_aktif.ayarla(f"{o.aktif_sayi} taksit", "")
        if o.son_ay is None:
            self.k_son.ayarla("Taksit yok", "", tema.IYI_YAZI)
        else:
            self.k_son.ayarla(ayh.ad(o.son_ay), f"{o.son_ay - bu_ay + 1} ay sonra son ödeme",
                              tema.IYI_YAZI)

        kartlar = sorted(veri.kartlar, key=lambda x: x.id)
        adlar: dict = {}
        renkler: dict = {}
        for i, kart in enumerate(kartlar):
            adlar[kart.id] = kart.ad
            renkler[kart.id] = tema.KART_RENKLERI[i] if i < len(tema.KART_RENKLERI) else tema.NOTR
        adlar[None] = "Kart dışı"
        renkler[None] = tema.KART_DISI_RENGI
        for t in veri.taksitler:  # silinmiş karta bağlı kalmış taksit
            if t.kart_id not in adlar:
                adlar[t.kart_id] = "?"
                renkler[t.kart_id] = tema.NOTR

        son = max(bu_ay + 5, min(o.son_ay or bu_ay, bu_ay + 35))
        yuk = aylik_yuk(veri, bu_ay, son)
        for ax in (self.ax_yuk, self.ax_oran, self.ax_kalan, self.ax_ilerleme):
            ax.clear()
        self._g_ip["yuk"] = g.taksit_yuku_grafigi(self.ax_yuk, yuk, adlar, renkler)
        self._g_ip["oran"] = g.taksit_orani_grafigi(self.ax_oran, yuk)
        # Kalan borç: ilk nokta geçen ayın ödemesinden sonraki (bu ay ödenmeden önceki) durum
        seri = kalan_borc_serisi(veri, bu_ay - 1, son)
        self._g_ip["kalan"] = g.kalan_taksit_grafigi(self.ax_kalan, list(range(bu_ay - 1, son + 1)),
                                                     seri, adlar, renkler)
        self._g_ip["ilerleme"] = g.taksit_ilerleme_grafigi(
            self.ax_ilerleme, [taksit_durumu(t, bugun) for t in veri.taksitler])
        self.g_alan.ciz()

    def _sekme_degisti(self):
        self.yenile()

    def duzenle(self, iid):
        t = next(x for x in self.depo.taksitler() if x.id == int(iid))
        taksit_formu(self, t)

    def sil(self, iid):
        self.depo.taksit_sil(int(iid))
        self.uyg.veri_degisti()

    def yenile(self):
        adlar = self.kart_adlari()
        taksitler = self.depo.taksitler()
        bu_ay = self.gecerli_ay()
        satirlar = []
        toplam_aylik = 0
        for t in taksitler:
            d = taksit_durumu(t, self.bugun())
            kalan, bitti = d.kalan, d.bitti
            toplam_aylik += t.odeme(bu_ay)
            satirlar.append((str(t.id), [
                t.ad, adlar.get(t.kart_id, KART_DISI if t.kart_id is None else "?"), tl(t.aylik),
                f"{t.sayi - kalan}/{t.sayi}",
                ayh.ad(t.ilk_ay), ayh.ad(t.son_ay), tl(t.aylik * kalan),
            ], ("soluk",) if bitti else ()))
        self.liste.tablo.doldur(satirlar)
        self.liste.ozet.configure(text=f"{ayh.ad(bu_ay)} taksit toplamı: {bicimle(toplam_aylik)}")
        self._grafikleri_ciz()

        # Takvim (bitmemişler, bitiş sırasına göre)
        aktif = sorted([t for t in taksitler if t.son_ay >= bu_ay], key=lambda t: (t.son_ay, t.ad))
        self.ax.clear()
        self._ipucu = g.taksit_takvimi(
            self.ax,
            [(t.ad, t.ilk_ay, t.son_ay, f"{ayh.kisa(t.son_ay)} · {bicimle(t.aylik, kurussuz=True)}/ay") for t in aktif],
            bu_ay,
        )
        self.grafik.ciz()

        biten: dict[int, list[Taksit]] = defaultdict(list)
        for t in aktif:
            biten[t.son_ay].append(t)
        self.bitenler.doldur([
            (str(a), [ayh.ad(a), ", ".join(t.ad for t in ts), "+" + bicimle(sum(t.aylik for t in ts))], ())
            for a, ts in sorted(biten.items())
        ])
