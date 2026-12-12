from __future__ import annotations

from collections import defaultdict

import customtkinter as ctk

from ...core import ay as ayh
from ...core.girdi import GirdiHatasi, tarih_ayristir
from ...core.modeller import Taksit
from ...core.para import bicimle
from .. import grafikler as g
from .. import tema
from ..bilesenler import Alan, Baslik, FormPenceresi, Sutun, Tablo, yazi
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
        liste = self.sekme.add("Liste")
        takvim = self.sekme.add("Bitiş takvimi")

        self.liste = ListeBolumu(
            liste,
            [Sutun("ad", "Ad", 220, esnek=True), Sutun("kart", "Kart", 150), Sutun("aylik", "Aylık", 120, "e"),
             Sutun("kalan", "Kalan", 70, "e"), Sutun("ilk", "İlk ödeme", 120), Sutun("son", "Son ödeme", 120),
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
            kalan = max(0, t.son_ay - max(bu_ay, t.ilk_ay) + 1)
            bitti = t.son_ay < bu_ay
            toplam_aylik += t.odeme(bu_ay)
            satirlar.append((str(t.id), [
                t.ad, adlar.get(t.kart_id, KART_DISI if t.kart_id is None else "?"), tl(t.aylik), kalan,
                ayh.ad(t.ilk_ay), ayh.ad(t.son_ay), tl(t.aylik * kalan),
            ], ("soluk",) if bitti else ()))
        self.liste.tablo.doldur(satirlar)
        self.liste.ozet.configure(text=f"{ayh.ad(bu_ay)} taksit toplamı: {bicimle(toplam_aylik)}")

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
