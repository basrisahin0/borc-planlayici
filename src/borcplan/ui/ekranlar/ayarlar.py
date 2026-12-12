from __future__ import annotations

import os
import subprocess
import sys
from tkinter import filedialog

import customtkinter as ctk

from ... import __version__
from ...core import ay as ayh
from ...data import konum
from ...data.yedek import geri_yukle, varsayilan_yedek_adi, yedek_al
from ...export.excel import excele_aktar
from .. import tema
from ..bilesenler import AySecici, Baslik, bilgi_goster, hata_goster, onayla, yazi
from ..ekran import Ekran


def _bolum(ust, baslik: str, aciklama: str = "") -> ctk.CTkFrame:
    kutu = ctk.CTkFrame(ust, fg_color=tema.KART_ZEMIN, corner_radius=10)
    kutu.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(kutu, text=baslik, font=yazi(15, True)).pack(anchor="w", padx=16, pady=(12, 0))
    if aciklama:
        ctk.CTkLabel(kutu, text=aciklama, font=yazi(12), text_color=tema.YAZI_IKINCIL, justify="left",
                     wraplength=800).pack(anchor="w", padx=16)
    ic = ctk.CTkFrame(kutu, fg_color="transparent")
    ic.pack(fill="x", padx=16, pady=(8, 14))
    return ic


def klasor_ac(yol) -> None:
    if sys.platform == "win32":
        os.startfile(yol)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(yol)])
    else:
        subprocess.Popen(["xdg-open", str(yol)])


class AyarlarEkrani(Ekran):
    baslik = "Ayarlar ve yedek"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Ayarlar ve yedek").pack(fill="x", pady=(0, 10))
        kaydir = ctk.CTkScrollableFrame(self, fg_color=tema.ZEMIN)
        kaydir.pack(fill="both", expand=True)

        ic = _bolum(kaydir, "Yedek", "Bütün verileriniz tek bir dosyada durur. Yedeği güvenli bir yere (USB, bulut "
                                     "klasörü) kaydedin. Geri yüklemeden önce mevcut veri otomatik yedeklenir.")
        ctk.CTkButton(ic, text="Yedek al…", command=self.yedek_al).pack(side="left")
        ctk.CTkButton(ic, text="Yedekten geri yükle…", command=self.geri_yukle, fg_color="transparent",
                      text_color=tema.YAZI, border_width=1, border_color=tema.CIZGI,
                      hover_color=tema.CIZGI).pack(side="left", padx=(8, 0))
        ctk.CTkButton(ic, text="Veri klasörünü aç", command=lambda: klasor_ac(konum.veri_dizini()),
                      fg_color="transparent", text_color=tema.YAZI, border_width=1, border_color=tema.CIZGI,
                      hover_color=tema.CIZGI).pack(side="left", padx=(8, 0))

        ic = _bolum(kaydir, "Excel'e aktar", "Ödeme planı, kartlar, taksitler, harcamalar, maaş ve gelir-giderler "
                                              "ayrı sayfalarda.")
        ctk.CTkButton(ic, text="Excel dosyası oluştur…", command=self.excel).pack(side="left")

        ic = _bolum(kaydir, "İlk ödeme ayı", "Planın başladığı ay. Kartların başlangıç borcu bu ayın ekstresine girer.")
        self.bas_ay = AySecici(ic, self.depo.baslangic_ay())
        self.bas_ay.pack(side="left")
        ctk.CTkButton(ic, text="Kaydet", width=80, command=self.bas_kaydet).pack(side="left", padx=(8, 0))

        ic = _bolum(kaydir, "Kategoriler")
        self.kat_listesi = ctk.CTkLabel(ic, text="", justify="left", wraplength=800, text_color=tema.YAZI)
        self.kat_listesi.pack(anchor="w")
        satir = ctk.CTkFrame(ic, fg_color="transparent")
        satir.pack(anchor="w", pady=(8, 0))
        self.kat_giris = ctk.CTkEntry(satir, width=180, placeholder_text="Kategori adı")
        self.kat_giris.pack(side="left")
        ctk.CTkButton(satir, text="Ekle", width=70, command=self.kat_ekle).pack(side="left", padx=(8, 0))
        ctk.CTkButton(satir, text="Sil", width=70, command=self.kat_sil, fg_color="transparent",
                      text_color=tema.KRITIK, border_width=1, border_color=tema.CIZGI,
                      hover_color=tema.CIZGI).pack(side="left", padx=(8, 0))
        ctk.CTkLabel(satir, text="(Silmek eski harcamaları değiştirmez.)", text_color=tema.YAZI_IKINCIL).pack(
            side="left", padx=(10, 0))

        ic = _bolum(kaydir, "Güncelleme", f"Kurulu sürüm: {__version__}. Açılışta GitHub'da yeni sürüm olup "
                                          "olmadığına bakılır. Güncellemede verileriniz korunur.")
        self.guncelleme = ctk.CTkSwitch(ic, text="Açılışta yeni sürümü denetle", command=self.guncelleme_kaydet)
        if self.depo.ayar("guncelleme_denetimi", "1") == "1":
            self.guncelleme.select()
        self.guncelleme.pack(side="left")
        ctk.CTkButton(ic, text="Şimdi denetle", width=110, command=lambda: self.uyg.guncelleme_denetle(sessiz=False),
                      fg_color="transparent", text_color=tema.YAZI, border_width=1, border_color=tema.CIZGI,
                      hover_color=tema.CIZGI).pack(side="left", padx=(12, 0))

        ctk.CTkLabel(kaydir, text=f"Veri dosyası: {self.depo.yol}", text_color=tema.YAZI_IKINCIL,
                     font=yazi(11)).pack(anchor="w", pady=(0, 10))

    def yenile(self):
        self.kat_listesi.configure(text=" · ".join(self.depo.kategoriler()) or "—")
        self.bas_ay.ayarla(self.depo.baslangic_ay())

    def yedek_al(self):
        yol = filedialog.asksaveasfilename(parent=self, title="Yedeği kaydet", defaultextension=".db",
                                           initialfile=varsayilan_yedek_adi(),
                                           filetypes=[("Borç Planlayıcı yedeği", "*.db")])
        if not yol:
            return
        try:
            yedek_al(self.depo, yol)
        except OSError as e:
            hata_goster(self, f"Yedek alınamadı: {e}")
            return
        bilgi_goster(self, f"Yedek kaydedildi:\n{yol}")

    def geri_yukle(self):
        yol = filedialog.askopenfilename(parent=self, title="Yedek seç",
                                         filetypes=[("Borç Planlayıcı yedeği", "*.db"), ("Tüm dosyalar", "*.*")])
        if not yol:
            return
        if not onayla(self, "Şu anki veriler seçilen yedekle değiştirilecek. (Önce otomatik yedek alınır.) "
                            "Devam edilsin mi?"):
            return
        try:
            self.uyg.depo_degistir(geri_yukle(self.depo, yol))
        except Exception as e:  # yedek dosyası bozuk vb.
            hata_goster(self, str(e))
            self.uyg.depo_yeniden_ac()
            return
        bilgi_goster(self, "Yedek geri yüklendi.")

    def excel(self):
        yol = filedialog.asksaveasfilename(parent=self, title="Excel dosyası", defaultextension=".xlsx",
                                           initialfile=f"borc-plani-{self.bugun().isoformat()}.xlsx",
                                           filetypes=[("Excel", "*.xlsx")])
        if not yol:
            return
        try:
            excele_aktar(self.depo.veri(), yol)
        except OSError as e:
            hata_goster(self, f"Dosya yazılamadı (Excel'de açık olabilir): {e}")
            return
        if onayla(self, "Excel dosyası oluşturuldu. Açılsın mı?", "Tamam"):
            klasor_ac(yol)

    def bas_kaydet(self):
        a = self.bas_ay.deger()
        self.depo.ayar_yaz("baslangic_ay", ayh.metin(a))
        self.uyg.veri_degisti()
        bilgi_goster(self, f"İlk ödeme ayı: {ayh.ad(a)}")

    def kat_ekle(self):
        self.depo.kategori_ekle(self.kat_giris.get())
        self.kat_giris.delete(0, "end")
        self.yenile()

    def kat_sil(self):
        ad = self.kat_giris.get().strip()
        if ad not in self.depo.kategoriler():
            hata_goster(self, "Silmek istediğiniz kategorinin adını kutuya aynen yazın.")
            return
        self.depo.kategori_sil(ad)
        self.kat_giris.delete(0, "end")
        self.yenile()

    def guncelleme_kaydet(self):
        self.depo.ayar_yaz("guncelleme_denetimi", "1" if self.guncelleme.get() else "0")
