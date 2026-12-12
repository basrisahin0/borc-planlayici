"""Ekranların ortak tabanı."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Callable

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from ..core import ay as ayh
from ..core.para import bicimle
from . import tema
from .bilesenler import KULLANICI_HATALARI, Sutun, Tablo, hata_goster, onayla

if TYPE_CHECKING:
    from ..data.depo import Depo
    from .uygulama import Uygulama


class Ekran(ctk.CTkFrame):
    baslik = ""

    def __init__(self, ust, uyg: "Uygulama"):
        super().__init__(ust, fg_color=tema.ZEMIN)
        self.uyg = uyg
        self.kirli = True

    @property
    def depo(self) -> "Depo":
        return self.uyg.depo

    def bugun(self) -> date:
        return self.uyg.bugun()

    def gecerli_ay(self) -> int:
        """Ekranlarda 'bu ay' olarak gösterilecek ödeme ayı."""
        return max(ayh.gecerli_ay(self.bugun()), self.depo.baslangic_ay())

    def yenile(self) -> None:  # alt sınıflar doldurur
        pass

    def goster(self) -> None:
        if self.kirli:
            self.yenile()
            self.kirli = False

    def kart_adlari(self) -> dict[int | None, str]:
        return {k.id: k.ad for k in self.depo.kartlar()}

    def guvenli(self, fn: Callable[[], None]) -> bool:
        try:
            fn()
            return True
        except KULLANICI_HATALARI as e:
            hata_goster(self, str(e))
            return False


class GrafikAlani(ctk.CTkFrame):
    """Matplotlib figürünü taşıyan kutu."""

    def __init__(self, ust, fig):
        super().__init__(ust, fg_color=tema.KART_ZEMIN, corner_radius=10)
        self.fig = fig
        self.canvas = FigureCanvasTkAgg(fig, master=self)
        w = self.canvas.get_tk_widget()
        w.configure(highlightthickness=0, bd=0)
        w.pack(fill="both", expand=True, padx=8, pady=8)

    def ciz(self):
        self.canvas.draw_idle()


class ListeBolumu(ctk.CTkFrame):
    """Üstte düğmeler, altta tablo: Ekle / Düzenle / Sil."""

    def __init__(self, ust, sutunlar: list[Sutun], *, ekle: Callable[[], None], duzenle: Callable[[str], None],
                 sil: Callable[[str], None], silme_sorusu: Callable[[str], str] | None = None,
                 ust_not: str = "", ekle_metni: str = "+ Ekle"):
        super().__init__(ust, fg_color="transparent")
        self._duzenle = duzenle
        self._sil = sil
        self._silme_sorusu = silme_sorusu or (lambda _: "Seçili kayıt silinsin mi?")
        arac = ctk.CTkFrame(self, fg_color="transparent")
        arac.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(arac, text=ekle_metni, width=110, command=ekle).pack(side="left")
        ctk.CTkButton(arac, text="Düzenle", width=90, fg_color="transparent", text_color=tema.YAZI, border_width=1,
                      border_color=tema.CIZGI, hover_color=tema.CIZGI,
                      command=self._duzenle_secili).pack(side="left", padx=(8, 0))
        ctk.CTkButton(arac, text="Sil", width=70, fg_color="transparent", text_color=tema.KRITIK, border_width=1,
                      border_color=tema.CIZGI, hover_color=tema.CIZGI,
                      command=self._sil_secili).pack(side="left", padx=(8, 0))
        self.ozet = ctk.CTkLabel(arac, text="", text_color=tema.YAZI_IKINCIL)
        self.ozet.pack(side="right")
        if ust_not:
            ctk.CTkLabel(self, text=ust_not, text_color=tema.YAZI_IKINCIL, justify="left",
                         wraplength=900).pack(anchor="w", pady=(0, 6))
        self.tablo = Tablo(self, sutunlar, cift_tik=duzenle, sil=self._sil_sor)
        self.tablo.pack(fill="both", expand=True)

    def _duzenle_secili(self):
        iid = self.tablo.secili()
        if iid is None:
            hata_goster(self, "Önce listeden bir kayıt seçin.")
            return
        self._duzenle(iid)

    def _sil_sor(self, iid: str):
        if onayla(self, self._silme_sorusu(iid)):
            self._sil(iid)

    def _sil_secili(self):
        iid = self.tablo.secili()
        if iid is None:
            hata_goster(self, "Önce listeden bir kayıt seçin.")
            return
        self._sil_sor(iid)


def tl(k: int) -> str:
    return bicimle(k)


def etiket_eksi(k: int) -> tuple[str, ...]:
    return ("eksi",) if k < 0 else ()
