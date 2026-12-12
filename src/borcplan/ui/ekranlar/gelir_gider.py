from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.hesap import maas_ay
from ...core.modeller import Kalem, Maas
from ...core.para import bicimle
from .. import tema
from ..bilesenler import Alan, Baslik, FormPenceresi, Sutun
from ..ekran import Ekran, ListeBolumu, tl


class GelirGiderEkrani(Ekran):
    baslik = "Gelir ve giderler"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Gelir ve giderler", "Maaş (zamlar dahil), ek gelirler ve kart dışı giderler").pack(
            fill="x", pady=(0, 8))
        self.sekme = ctk.CTkTabview(self, fg_color=tema.ZEMIN, segmented_button_selected_color=tema.VURGU)
        self.sekme.pack(fill="both", expand=True)

        self.maas = ListeBolumu(
            self.sekme.add("Maaş"),
            [Sutun("ay", "Geçerli olduğu ay", 200), Sutun("tutar", "Net maaş", 160, "e"),
             Sutun("not", "", 300, esnek=True)],
            ekle=lambda: self._maas_formu(None), duzenle=self._maas_duzenle, sil=self._maas_sil,
            ust_not=("Maaş her ayın 1'inde yatar. Zam için ileri tarihli yeni bir kayıt ekleyin: "
                     "o aydan itibaren yeni tutar kullanılır."),
            ekle_metni="+ Maaş / zam",
        )
        self.maas.pack(fill="both", expand=True)

        kalem_sutunlari = [
            Sutun("ad", "Ad", 200, esnek=True), Sutun("tutar", "Tutar", 130, "e"), Sutun("tekrar", "Sıklık", 110),
            Sutun("bas", "Başlangıç", 120), Sutun("bit", "Bitiş", 120), Sutun("kat", "Kategori", 120),
        ]
        self.gelir = ListeBolumu(
            self.sekme.add("Ek gelirler"), kalem_sutunlari,
            ekle=lambda: self._kalem_formu("gelir", None), duzenle=self._kalem_duzenle, sil=self._kalem_sil,
            ust_not="Tek seferlik (ikramiye vb.) ya da her ay tekrarlayan (kira geliri vb.) gelirler.",
        )
        self.gelir.pack(fill="both", expand=True)
        self.gider = ListeBolumu(
            self.sekme.add("Kart dışı giderler"), kalem_sutunlari + [Sutun("tur", "Tür", 80)],
            ekle=lambda: self._kalem_formu("gider", None), duzenle=self._kalem_duzenle, sil=self._kalem_sil,
            ust_not="Kartla ödenmeyen giderler: kira, aidat, faturalar vb. Tek seferlik ya da her ay tekrarlayan.",
        )
        self.gider.pack(fill="both", expand=True)

    # ---- maaş -------------------------------------------------------------
    def _maas_formu(self, m: Maas | None):
        alanlar = [
            Alan("tutar", "Net maaş (₺)", "tutar", m.tutar if m else None),
            Alan("ay", "Geçerli olduğu ilk ay", "ay", m.gecerli_ay if m else self.depo.baslangic_ay(),
                 ipucu="Zam için zammın yattığı ilk ayı seçin."),
        ]

        def kaydet(d):
            if m:
                self.depo.maas_guncelle(Maas(m.id, d["tutar"], d["ay"]))
            else:
                self.depo.maas_ekle(d["tutar"], d["ay"])
            self.uyg.veri_degisti()

        FormPenceresi(self, "Maaşı düzenle" if m else "Maaş / zam ekle", alanlar, kaydet, bugun=self.bugun())

    def _maas_duzenle(self, iid):
        self._maas_formu(next(m for m in self.depo.maaslar() if m.id == int(iid)))

    def _maas_sil(self, iid):
        self.depo.maas_sil(int(iid))
        self.uyg.veri_degisti()

    # ---- kalemler ---------------------------------------------------------
    def _kalem_formu(self, tur: str, k: Kalem | None):
        gider = tur == "gider"
        alanlar = [
            Alan("ad", "Ad", "metin", k.ad if k else ""),
            Alan("tutar", "Tutar (₺)", "tutar", k.tutar if k else None),
            Alan("tekrarli", "Her ay tekrarlansın", "onay", k.tekrarli if k else gider),
            Alan("bas", "Ay (tekrarlıda başlangıç)", "ay", k.baslangic_ay if k else self.gecerli_ay()),
            Alan("bit", "Bitiş ayı", "ay_bos", k.bitis_ay if k else None,
                 ipucu="Tekrarlı kalemde '—' seçilirse süresiz devam eder."),
            Alan("kat", "Kategori", "yazilabilir", (k.kategori if k else "") or ("Faturalar" if gider else ""),
                 [(c, c) for c in self.depo.kategoriler()]),
        ]
        if gider:
            alanlar.append(Alan("zorunlu", "Zorunlu", "onay", k.zorunlu if k else True))

        def degisince(form, anahtar):
            if anahtar == "tekrarli":
                form.etkin("bit", form.ham("tekrarli"))

        def kaydet(d):
            if d["kat"]:
                self.depo.kategori_ekle(d["kat"])
            yeni = Kalem(k.id if k else 0, tur, d["ad"], d["tutar"], d["bas"], d["tekrarli"],
                         d["bit"] if d["tekrarli"] else None, d["kat"], d.get("zorunlu", True))
            if k:
                self.depo.kalem_guncelle(yeni)
            else:
                self.depo.kalem_ekle(yeni)
            self.uyg.veri_degisti()

        baslik = ("Gideri" if gider else "Geliri") + (" düzenle" if k else " ekle")
        form = FormPenceresi(self, baslik, alanlar, kaydet, degisince=degisince, bugun=self.bugun())
        form.etkin("bit", bool(form.ham("tekrarli")))

    def _kalem_duzenle(self, iid):
        k = next(x for x in self.depo.kalemler() if x.id == int(iid))
        self._kalem_formu(k.tur, k)

    def _kalem_sil(self, iid):
        self.depo.kalem_sil(int(iid))
        self.uyg.veri_degisti()

    # ---- yenile -----------------------------------------------------------
    def yenile(self):
        bu_ay = self.gecerli_ay()
        maaslar = self.depo.maaslar()
        simdiki = maas_ay(maaslar, bu_ay)
        satirlar = []
        for m in maaslar:
            if m.gecerli_ay > bu_ay:
                aciklama = "ileri tarihli (zam)"
            elif maas_ay(maaslar, bu_ay) == m.tutar and m.gecerli_ay == max(
                    x.gecerli_ay for x in maaslar if x.gecerli_ay <= bu_ay):
                aciklama = "şu an geçerli"
            else:
                aciklama = "geçmiş"
            satirlar.append((str(m.id), [ayh.ad(m.gecerli_ay), tl(m.tutar), aciklama],
                             ("soluk",) if aciklama == "geçmiş" else ()))
        self.maas.tablo.doldur(satirlar)
        self.maas.ozet.configure(text=f"{ayh.ad(bu_ay)} maaşı: {bicimle(simdiki)}")

        for liste, tur in ((self.gelir, "gelir"), (self.gider, "gider")):
            satirlar = []
            aylik = 0
            for k in self.depo.kalemler(tur):
                aylik += k.tutar_ay(bu_ay)
                bitis = "—"
                if k.tekrarli:
                    bitis = ayh.ad(k.bitis_ay) if k.bitis_ay is not None else "Süresiz"
                bitti = (k.tekrarli and k.bitis_ay is not None and k.bitis_ay < bu_ay) or (
                    not k.tekrarli and k.baslangic_ay < bu_ay)
                degerler = [k.ad, tl(k.tutar), "Her ay" if k.tekrarli else "Tek sefer", ayh.ad(k.baslangic_ay),
                            bitis, k.kategori]
                if tur == "gider":
                    degerler.append("Zorunlu" if k.zorunlu else "Keyfi")
                satirlar.append((str(k.id), degerler, ("soluk",) if bitti else ()))
            liste.tablo.doldur(satirlar)
            liste.ozet.configure(text=f"{ayh.ad(bu_ay)} toplamı: {bicimle(aylik)}")
