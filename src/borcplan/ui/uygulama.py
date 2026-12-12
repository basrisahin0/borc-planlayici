"""Ana pencere: sol menü, ekranlar, hızlı harcama kısayolu, sürüm denetimi."""

from __future__ import annotations

import sys
import threading
import webbrowser
from datetime import date
from pathlib import Path

import customtkinter as ctk

from .. import UYGULAMA_ADI, __version__
from ..data import konum
from ..data.depo import Depo
from ..update import denetim
from . import tema
from .bilesenler import bilgi_goster, onayla, tablo_stili_kur, yazi
from .ekranlar.ayarlar import AyarlarEkrani
from .ekranlar.gelir_gider import GelirGiderEkrani
from .ekranlar.harcamalar import HarcamalarEkrani
from .ekranlar.kartlar import KartlarEkrani
from .ekranlar.odeme_tablosu import OdemeTablosuEkrani
from .ekranlar.ozet import OzetEkrani
from .ekranlar.senaryolar import AlirsamEkrani, ErkenKapatmaEkrani
from .ekranlar.taksitler import TaksitlerEkrani
from .hizli_harcama import HizliHarcama

MENU = [
    ("ozet", "Özet", OzetEkrani),
    ("tablo", "Ödeme tablosu", OdemeTablosuEkrani),
    ("taksit", "Taksitler", TaksitlerEkrani),
    ("harcama", "Harcamalar", HarcamalarEkrani),
    ("gelir", "Gelir / gider", GelirGiderEkrani),
    ("kart", "Kartlar", KartlarEkrani),
    ("alirsam", "Alırsam ne olur?", AlirsamEkrani),
    ("erken", "Erken kapatma", ErkenKapatmaEkrani),
    ("ayar", "Ayarlar ve yedek", AyarlarEkrani),
]


class Uygulama(ctk.CTk):
    def __init__(self, depo: Depo, *, bugun: date | None = None, guncelleme: bool = True):
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.depo = depo
        self._bugun = bugun
        self.title(f"{UYGULAMA_ADI} {__version__}")
        self.geometry("1320x860")
        self.minsize(1100, 720)
        self.configure(fg_color=tema.ZEMIN)
        self._simge_kur()
        tablo_stili_kur(self)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.menu = ctk.CTkFrame(self, fg_color=tema.KART_ZEMIN, corner_radius=0, width=210)
        self.menu.grid(row=0, column=0, sticky="nsw")
        self.menu.grid_propagate(False)
        ctk.CTkLabel(self.menu, text=UYGULAMA_ADI, font=yazi(17, True)).pack(anchor="w", padx=18, pady=(18, 14))
        self.dugmeler: dict[str, ctk.CTkButton] = {}
        for anahtar, metin, _ in MENU:
            b = ctk.CTkButton(self.menu, text=metin, anchor="w", height=36, corner_radius=8, font=yazi(13),
                              fg_color="transparent", text_color=tema.YAZI, hover_color=tema.ZEMIN,
                              command=lambda k=anahtar: self.goster(k))
            b.pack(fill="x", padx=10, pady=1)
            self.dugmeler[anahtar] = b
        alt = ctk.CTkFrame(self.menu, fg_color="transparent")
        alt.pack(side="bottom", fill="x", padx=10, pady=14)
        self.guncelleme_d = ctk.CTkButton(alt, text="", fg_color=tema.UYARI, text_color=tema.YAZI,
                                          hover_color="#e8a40f", command=self._guncelleme_goster)
        self._harcama_d = ctk.CTkButton(alt, text="+ Harcama  (Ctrl+N)", height=38, font=yazi(13, True),
                                        command=self.hizli_harcama_ac)
        self._harcama_d.pack(fill="x")
        ctk.CTkLabel(alt, text=f"Sürüm {__version__}", font=yazi(11), text_color=tema.YAZI_IKINCIL).pack(
            anchor="w", pady=(8, 0))

        self.icerik = ctk.CTkFrame(self, fg_color=tema.ZEMIN, corner_radius=0)
        self.icerik.grid(row=0, column=1, sticky="nsew", padx=22, pady=18)
        self.ekranlar: dict = {}
        self.aktif: str | None = None
        self._yeni_surum: denetim.YeniSurum | None = None
        self._hizli: HizliHarcama | None = None

        self.bind_all("<Control-n>", lambda e: self.hizli_harcama_ac())
        self.bind_all("<Control-N>", lambda e: self.hizli_harcama_ac())
        self.protocol("WM_DELETE_WINDOW", self.kapat)
        self.goster("ozet")
        if guncelleme and self.depo.ayar("guncelleme_denetimi", "1") == "1":
            self.after(1500, self.guncelleme_denetle)

    def report_callback_exception(self, tur, deger, iz):  # noqa: N802  (Tk adı)
        """Beklenmeyen hatayı sessizce yutmak yerine kullanıcıya göster."""
        import traceback

        metin = "".join(traceback.format_exception(tur, deger, iz))
        try:
            (konum.veri_dizini() / "hata.log").open("a", encoding="utf-8").write(metin + "\n")
        except OSError:
            pass
        from tkinter import messagebox

        messagebox.showerror("Beklenmeyen hata", f"{deger}\n\nAyrıntı hata.log dosyasına yazıldı "
                                                 "(Ayarlar → Veri klasörünü aç).", parent=self)

    def _simge_kur(self) -> None:
        kok = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
        simge = kok / "assets" / "simge.ico"
        if sys.platform == "win32" and simge.exists():
            try:
                self.iconbitmap(str(simge))
            except Exception:
                pass

    # ---- genel ----------------------------------------------------------
    def bugun(self) -> date:
        return self._bugun or date.today()

    def goster(self, anahtar: str) -> None:
        if anahtar not in self.ekranlar:
            sinif = next(s for k, _, s in MENU if k == anahtar)
            self.ekranlar[anahtar] = sinif(self.icerik, self)
        if self.aktif and self.aktif != anahtar:
            self.ekranlar[self.aktif].pack_forget()
        ekran = self.ekranlar[anahtar]
        ekran.pack(fill="both", expand=True)
        ekran.goster()
        for k, b in self.dugmeler.items():
            b.configure(fg_color=tema.SERI_1_ACIK if k == anahtar else "transparent",
                        font=yazi(13, k == anahtar))
        self.aktif = anahtar

    def veri_degisti(self) -> None:
        for e in self.ekranlar.values():
            e.kirli = True
        if self.aktif:
            self.ekranlar[self.aktif].goster()

    def hizli_harcama_ac(self) -> None:
        if self._hizli is not None and self._hizli.winfo_exists():
            self._hizli.lift()
            self._hizli.tutar.focus_set()
            return
        self._hizli = HizliHarcama(self)

    def depo_degistir(self, yeni: Depo) -> None:
        self.depo = yeni
        self.veri_degisti()

    def depo_yeniden_ac(self) -> None:
        try:
            self.depo.baglanti.execute("SELECT 1")
        except Exception:
            self.depo = Depo(konum.db_yolu(), yedek_dizini=konum.yedek_dizini())
            self.veri_degisti()

    def kapat(self) -> None:
        try:
            self.depo.kapat()
        finally:
            self.destroy()

    # ---- güncelleme -----------------------------------------------------
    def guncelleme_denetle(self, sessiz: bool = True) -> None:
        def calis():
            sonuc = denetim.denetle()
            self.after(0, lambda: self._guncelleme_sonucu(sonuc, sessiz))

        threading.Thread(target=calis, daemon=True).start()

    def _guncelleme_sonucu(self, sonuc: denetim.YeniSurum | None, sessiz: bool) -> None:
        if sonuc is None:
            if not sessiz:
                bilgi_goster(self, f"Güncel sürümü kullanıyorsunuz ({__version__}) ya da GitHub'a ulaşılamadı.",
                             "Güncelleme")
            return
        self._yeni_surum = sonuc
        self.guncelleme_d.configure(text=f"Yeni sürüm: {sonuc.surum}")
        self.guncelleme_d.pack(fill="x", pady=(0, 8), before=self._harcama_d)
        if not sessiz:
            self._guncelleme_goster()

    def _guncelleme_goster(self) -> None:
        y = self._yeni_surum
        if y is None:
            return
        notlar = (y.notlar[:600] + "…") if len(y.notlar) > 600 else y.notlar
        metin = (f"Yeni sürüm çıktı: {y.surum} (kurulu: {__version__})\n\n{notlar}\n\n"
                 "Güncellemek için yeni .exe'yi indirip eskisinin yerine koymanız yeterli; "
                 "verileriniz ayrı klasörde durduğu için korunur.\n\nİndirme sayfası açılsın mı?")
        if onayla(self, metin, "Güncelleme var"):
            webbrowser.open(y.indirme or y.adres)
