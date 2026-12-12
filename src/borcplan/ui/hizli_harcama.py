"""Hızlı harcama girişi: tek pencere, tamamen klavyeyle.

Tutar → Tab → Kategori → Tab → Kart → Tab → Tarih → Tab → Not → Enter.
Alt+Z zorunlu, Alt+K keyfi. Enter kaydeder ve yeni girişe hazırlar, Esc kapatır.
Son kullanılan kart ve kategori hatırlanır.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import customtkinter as ctk

from ..core import ay as ayh
from ..core.girdi import tarih_ayristir, tarih_metni
from ..core.para import ayristir, bicimle
from . import tema
from .bilesenler import KULLANICI_HATALARI, yazi

if TYPE_CHECKING:
    from .uygulama import Uygulama

NAKIT = "Nakit / hesaptan"


class HizliHarcama(ctk.CTkToplevel):
    def __init__(self, uyg: "Uygulama"):
        super().__init__(uyg)
        self.uyg = uyg
        self.depo = uyg.depo
        self.title("Hızlı harcama")
        self.resizable(False, False)
        self.configure(fg_color=tema.ZEMIN)
        self.kartlar = self.depo.kartlar()
        self.kart_adlari = [k.ad for k in self.kartlar] + [NAKIT]

        g = ctk.CTkFrame(self, fg_color=tema.KART_ZEMIN, corner_radius=10)
        g.pack(fill="both", expand=True, padx=14, pady=14)
        g.grid_columnconfigure(1, weight=1)

        def etiket(metin, satir):
            ctk.CTkLabel(g, text=metin, font=yazi()).grid(row=satir, column=0, sticky="w", padx=(16, 10), pady=5)

        etiket("Tutar (₺)", 0)
        self.tutar = ctk.CTkEntry(g, width=200, font=yazi(18, True), placeholder_text="0,00")
        self.tutar.grid(row=0, column=1, sticky="w", padx=(0, 16), pady=(14, 5))

        etiket("Kategori", 1)
        son_kat = self.depo.ayar("son_kategori", "Market")
        self.kategori = ctk.CTkComboBox(g, values=self.depo.kategoriler(), width=220, font=yazi())
        self.kategori.set(son_kat)
        self.kategori.grid(row=1, column=1, sticky="w", padx=(0, 16), pady=5)

        etiket("Kart", 2)
        son_kart = self.depo.ayar("son_kart")
        varsayilan = next((k.ad for k in self.kartlar if str(k.id) == son_kart), None)
        if varsayilan is None:
            varsayilan = NAKIT if son_kart == "nakit" or not self.kartlar else self.kartlar[0].ad
        self.kart = ctk.CTkComboBox(g, values=self.kart_adlari, width=220, font=yazi(),
                                    command=lambda _: self._donem_goster())
        self.kart.set(varsayilan)
        self.kart.grid(row=2, column=1, sticky="w", padx=(0, 16), pady=5)

        etiket("Tarih", 3)
        self.tarih = ctk.CTkEntry(g, width=140, font=yazi())
        self.tarih.insert(0, tarih_metni(uyg.bugun()))
        self.tarih.grid(row=3, column=1, sticky="w", padx=(0, 16), pady=5)

        etiket("Not", 4)
        self.notu = ctk.CTkEntry(g, width=280, font=yazi(), placeholder_text="kısa not (isteğe bağlı)")
        self.notu.grid(row=4, column=1, sticky="w", padx=(0, 16), pady=5)

        etiket("Tür", 5)
        self.tur = ctk.CTkSegmentedButton(g, values=["Zorunlu", "Keyfi"], font=yazi(),
                                          selected_color=tema.VURGU)
        self.tur.set("Keyfi" if self.depo.ayar("son_tur") == "keyfi" else "Zorunlu")
        self.tur.grid(row=5, column=1, sticky="w", padx=(0, 16), pady=5)

        self.donem = ctk.CTkLabel(g, text="", font=yazi(12), text_color=tema.VURGU_KOYU)
        self.donem.grid(row=6, column=0, columnspan=2, sticky="w", padx=16, pady=(6, 0))
        self.durum = ctk.CTkLabel(g, text="", font=yazi(12), text_color=tema.YAZI_IKINCIL)
        self.durum.grid(row=7, column=0, columnspan=2, sticky="w", padx=16)
        ctk.CTkLabel(g, text="Enter: kaydet ve yenisini gir · Alt+Z / Alt+K: zorunlu / keyfi · Esc: kapat",
                     font=yazi(11), text_color=tema.YAZI_IKINCIL).grid(row=8, column=0, columnspan=2, sticky="w",
                                                                         padx=16, pady=(4, 14))

        self.bind("<Return>", lambda e: self.kaydet())
        self.bind("<KP_Enter>", lambda e: self.kaydet())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Alt-z>", lambda e: self.tur.set("Zorunlu"))
        self.bind("<Alt-k>", lambda e: self.tur.set("Keyfi"))
        self.bind("<Alt-Z>", lambda e: self.tur.set("Zorunlu"))
        self.bind("<Alt-K>", lambda e: self.tur.set("Keyfi"))
        self.tarih.bind("<KeyRelease>", lambda e: self._donem_goster())
        self.kart.bind("<KeyRelease>", lambda e: self._donem_goster())
        self._donem_goster()
        self.transient(uyg)
        self.after(60, self._odakla)

    def _odakla(self):
        self.lift()
        self.focus_force()
        self.tutar.focus_set()

    def _kart_bul(self):
        yazilan = self.kart.get().strip().casefold()
        if yazilan == NAKIT.casefold() or yazilan == "nakit":
            return "nakit"
        for k in self.kartlar:
            if k.ad.casefold() == yazilan:
                return k
        eslesen = [k for k in self.kartlar if k.ad.casefold().startswith(yazilan)] if yazilan else []
        if len(eslesen) == 1:
            return eslesen[0]
        return None

    def _donem_goster(self):
        try:
            t = tarih_ayristir(self.tarih.get(), self.uyg.bugun())
        except KULLANICI_HATALARI:
            self.donem.configure(text="")
            return
        kart = self._kart_bul()
        if kart == "nakit":
            self.donem.configure(text=f"→ {ayh.ad(ayh.tarihten(t))} ayının nakit giderlerine yazılır")
        elif kart is None:
            self.donem.configure(text="")
        else:
            self.donem.configure(text=f"→ {ayh.ad(ayh.ekstre_ayi(t))} ekstresine girer ({kart.ad})")

    def _kategori_bul(self) -> str:
        yazilan = self.kategori.get().strip()
        if not yazilan:
            raise ValueError("Kategori boş olamaz.")
        mevcut = self.depo.kategoriler()
        for k in mevcut:
            if k.casefold() == yazilan.casefold():
                return k
        eslesen = [k for k in mevcut if k.casefold().startswith(yazilan.casefold())]
        if len(eslesen) == 1:
            return eslesen[0]
        self.depo.kategori_ekle(yazilan)
        return yazilan

    def kaydet(self):
        try:
            tutar = ayristir(self.tutar.get())
            if tutar <= 0:
                raise ValueError("Tutar sıfırdan büyük olmalı.")
            kart = self._kart_bul()
            if kart is None:
                raise ValueError(f"'{self.kart.get()}' adlı kart bulunamadı.")
            kategori = self._kategori_bul()
            tarih = tarih_ayristir(self.tarih.get(), self.uyg.bugun())
            zorunlu = self.tur.get() != "Keyfi"
            kart_id = None if kart == "nakit" else kart.id
            self.depo.harcama_ekle(tarih, tutar, kategori, kart_id, self.notu.get(), zorunlu)
        except KULLANICI_HATALARI as e:
            self.durum.configure(text=str(e), text_color=tema.KRITIK)
            return
        self.depo.ayar_yaz("son_kategori", kategori)
        self.depo.ayar_yaz("son_kart", "nakit" if kart_id is None else str(kart_id))
        self.depo.ayar_yaz("son_tur", "zorunlu" if zorunlu else "keyfi")
        self.kategori.configure(values=self.depo.kategoriler())
        self.kategori.set(kategori)
        self.kart.set(NAKIT if kart_id is None else kart.ad)
        self.durum.configure(
            text=f"Kaydedildi: {bicimle(tutar)} · {kategori} · {NAKIT if kart_id is None else kart.ad} · {tarih_metni(tarih)}",
            text_color=tema.IYI_YAZI,
        )
        self.tutar.delete(0, "end")
        self.notu.delete(0, "end")
        self.tutar.focus_set()
        self.uyg.veri_degisti()
