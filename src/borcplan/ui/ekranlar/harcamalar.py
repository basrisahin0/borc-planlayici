from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.girdi import tarih_metni
from ...core.modeller import Harcama
from ...core.para import bicimle
from .. import tema
from ..bilesenler import Alan, Baslik, FormPenceresi, Sutun, yazi
from ..ekran import Ekran, ListeBolumu, tl
from ..hizli_harcama import NAKIT

TUMU = "Tümü"


class HarcamalarEkrani(Ekran):
    baslik = "Harcamalar"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Harcamalar", "Tek tek girilen harcamalar. Hızlı giriş için her ekranda Ctrl+N.").pack(
            fill="x", pady=(0, 8))
        suzgec = ctk.CTkFrame(self, fg_color="transparent")
        suzgec.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(suzgec, text="Ekstre ayı", font=yazi(12)).pack(side="left")
        self.f_ay = ctk.CTkOptionMenu(suzgec, values=[TUMU], width=150, command=lambda _: self.yenile())
        self.f_ay.pack(side="left", padx=(6, 16))
        ctk.CTkLabel(suzgec, text="Kart", font=yazi(12)).pack(side="left")
        self.f_kart = ctk.CTkOptionMenu(suzgec, values=[TUMU], width=160, command=lambda _: self.yenile())
        self.f_kart.pack(side="left", padx=(6, 16))
        ctk.CTkLabel(suzgec, text="Kategori", font=yazi(12)).pack(side="left")
        self.f_kat = ctk.CTkOptionMenu(suzgec, values=[TUMU], width=150, command=lambda _: self.yenile())
        self.f_kat.pack(side="left", padx=(6, 16))
        ctk.CTkLabel(suzgec, text="Tür", font=yazi(12)).pack(side="left")
        self.f_tur = ctk.CTkOptionMenu(suzgec, values=[TUMU, "Zorunlu", "Keyfi"], width=110,
                                       command=lambda _: self.yenile())
        self.f_tur.pack(side="left", padx=(6, 0))

        self.liste = ListeBolumu(
            self,
            [Sutun("tarih", "Tarih", 100), Sutun("tutar", "Tutar", 120, "e"), Sutun("kat", "Kategori", 130),
             Sutun("kart", "Kart", 140), Sutun("tur", "Tür", 80), Sutun("ekstre", "Ekstre", 110),
             Sutun("not", "Not", 260, esnek=True)],
            ekle=self.uyg.hizli_harcama_ac, duzenle=self.duzenle, sil=self.sil,
            silme_sorusu=lambda iid: "Bu harcama silinsin mi?", ekle_metni="+ Hızlı giriş",
        )
        self.liste.pack(fill="both", expand=True)

    @staticmethod
    def _ekstre(h: Harcama) -> int:
        return ayh.ekstre_ayi(h.tarih) if h.kart_id is not None else ayh.tarihten(h.tarih)

    def yenile(self):
        harcamalar = self.depo.harcamalar()
        adlar = self.kart_adlari()

        aylar = sorted({self._ekstre(h) for h in harcamalar}, reverse=True)
        ay_secenek = [TUMU] + [ayh.ad(a) for a in aylar]
        self.f_ay.configure(values=ay_secenek)
        if self.f_ay.get() not in ay_secenek:
            self.f_ay.set(TUMU)
        kart_secenek = [TUMU] + [k.ad for k in self.depo.kartlar()] + [NAKIT]
        self.f_kart.configure(values=kart_secenek)
        if self.f_kart.get() not in kart_secenek:
            self.f_kart.set(TUMU)
        kat_secenek = [TUMU] + sorted({h.kategori for h in harcamalar} | set(self.depo.kategoriler()))
        self.f_kat.configure(values=kat_secenek)
        if self.f_kat.get() not in kat_secenek:
            self.f_kat.set(TUMU)

        sec_ay, sec_kart, sec_kat, sec_tur = self.f_ay.get(), self.f_kart.get(), self.f_kat.get(), self.f_tur.get()
        satirlar = []
        toplam = 0
        for h in harcamalar:
            kart_adi = adlar.get(h.kart_id, "?") if h.kart_id is not None else NAKIT
            e = self._ekstre(h)
            if sec_ay != TUMU and ayh.ad(e) != sec_ay:
                continue
            if sec_kart != TUMU and kart_adi != sec_kart:
                continue
            if sec_kat != TUMU and h.kategori != sec_kat:
                continue
            if sec_tur != TUMU and (sec_tur == "Zorunlu") != h.zorunlu:
                continue
            toplam += h.tutar
            satirlar.append((str(h.id), [
                tarih_metni(h.tarih), tl(h.tutar), h.kategori, kart_adi, "Zorunlu" if h.zorunlu else "Keyfi",
                ayh.ad(e) if h.kart_id is not None else "—", h.notu,
            ], ()))
        self.liste.tablo.doldur(satirlar)
        self.liste.ozet.configure(text=f"{len(satirlar)} kayıt · Toplam {bicimle(toplam)}",
                                  text_color=tema.YAZI)

    def duzenle(self, iid):
        h = next(x for x in self.depo.harcamalar() if x.id == int(iid))
        kartlar = self.depo.kartlar()
        alanlar = [
            Alan("tarih", "Tarih", "tarih", h.tarih),
            Alan("tutar", "Tutar (₺)", "tutar", h.tutar),
            Alan("kat", "Kategori", "yazilabilir", h.kategori, [(k, k) for k in self.depo.kategoriler()]),
            Alan("kart", "Kart", "secim", h.kart_id, [(k.ad, k.id) for k in kartlar] + [(NAKIT, None)]),
            Alan("not", "Not", "metin", h.notu),
            Alan("zorunlu", "Zorunlu", "onay", h.zorunlu, ipucu="İşaretli değilse keyfi harcama sayılır."),
        ]

        def kaydet(d):
            self.depo.kategori_ekle(d["kat"])
            self.depo.harcama_guncelle(Harcama(h.id, d["tarih"], d["tutar"], d["kat"], d["kart"], d["not"],
                                               d["zorunlu"]))
            self.uyg.veri_degisti()

        FormPenceresi(self, "Harcamayı düzenle", alanlar, kaydet, bugun=self.bugun())

    def sil(self, iid):
        self.depo.harcama_sil(int(iid))
        self.uyg.veri_degisti()
