"""Ekranlarda ortak kullanılan bileşenler: tablo, form penceresi, ay seçici."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass, field
from datetime import date
from tkinter import messagebox, ttk
from typing import Any, Callable

import customtkinter as ctk

from ..core import ay as ayh
from ..core.girdi import GirdiHatasi, tamsayi_ayristir, tarih_ayristir, tarih_metni
from ..core.para import TutarHatasi, ayristir, girdi_metni
from ..data.depo import DepoHatasi
from . import tema

KULLANICI_HATALARI = (DepoHatasi, TutarHatasi, GirdiHatasi, ValueError)


def yazi(boyut: int = 13, kalin: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family=tema.YAZI_AILESI, size=boyut, weight="bold" if kalin else "normal")


def hata_goster(ust, metin: str) -> None:
    messagebox.showerror("Hata", metin, parent=ust)


def bilgi_goster(ust, metin: str, baslik: str = "Bilgi") -> None:
    messagebox.showinfo(baslik, metin, parent=ust)


def onayla(ust, metin: str, baslik: str = "Onay") -> bool:
    return messagebox.askyesno(baslik, metin, parent=ust)


def tablo_stili_kur(kok: tk.Misc) -> None:
    stil = ttk.Style(kok)
    try:
        stil.theme_use("clam")
    except tk.TclError:
        pass
    stil.configure(
        "Treeview",
        font=(tema.YAZI_AILESI, 11),
        rowheight=28,
        background=tema.KART_ZEMIN,
        fieldbackground=tema.KART_ZEMIN,
        foreground=tema.YAZI,
        bordercolor=tema.CIZGI,
        borderwidth=0,
    )
    stil.configure(
        "Treeview.Heading",
        font=(tema.YAZI_AILESI, 11, "bold"),
        background=tema.ZEMIN,
        foreground=tema.YAZI,
        relief="flat",
        padding=(6, 6),
    )
    stil.map("Treeview", background=[("selected", tema.SERI_1_ACIK)], foreground=[("selected", tema.YAZI)])
    stil.map("Treeview.Heading", background=[("active", tema.CIZGI)])


# ---------------------------------------------------------------------------
@dataclass
class Sutun:
    anahtar: str
    baslik: str
    genislik: int = 120
    hiza: str = "w"  # w: sola, e: sağa (tutarlar), center
    esnek: bool = False


class Tablo(ctk.CTkFrame):
    """Kaydırılabilir ttk.Treeview sarmalayıcısı."""

    def __init__(self, ust, sutunlar: list[Sutun], *, cift_tik: Callable[[str], None] | None = None,
                 sil: Callable[[str], None] | None = None, yukseklik: int = 12):
        super().__init__(ust, fg_color=tema.KART_ZEMIN, corner_radius=8)
        self.sutunlar = sutunlar
        self.agac = ttk.Treeview(self, columns=[s.anahtar for s in sutunlar], show="headings",
                                 height=yukseklik, selectmode="browse")
        for s in sutunlar:
            self.agac.heading(s.anahtar, text=s.baslik, anchor=s.hiza)
            self.agac.column(s.anahtar, width=s.genislik, minwidth=50, anchor=s.hiza, stretch=s.esnek)
        kaydirma = ctk.CTkScrollbar(self, command=self.agac.yview)
        yatay = ctk.CTkScrollbar(self, orientation="horizontal", command=self.agac.xview)
        self.agac.configure(yscrollcommand=kaydirma.set, xscrollcommand=yatay.set)
        self.agac.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=(6, 0))
        kaydirma.grid(row=0, column=1, sticky="ns", pady=6)
        yatay.grid(row=1, column=0, sticky="ew", padx=6)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.agac.tag_configure("eksi", foreground=tema.KRITIK)
        self.agac.tag_configure("toplam", font=(tema.YAZI_AILESI, 11, "bold"), background=tema.ZEMIN)
        self.agac.tag_configure("soluk", foreground=tema.YAZI_IKINCIL)
        self.agac.tag_configure("vurgu", background="#eef5fd")
        if cift_tik:
            self.agac.bind("<Double-1>", lambda e: self._cagir(cift_tik, e))
            self.agac.bind("<Return>", lambda e: self._cagir(cift_tik))
        if sil:
            self.agac.bind("<Delete>", lambda e: self._cagir(sil))

    def _cagir(self, fn, olay=None):
        if olay is not None:
            satir = self.agac.identify_row(olay.y)
            if not satir:
                return
            self.agac.selection_set(satir)
        iid = self.secili()
        if iid is not None:
            fn(iid)

    def doldur(self, satirlar: list[tuple[str, list[Any], tuple[str, ...]]]) -> None:
        secili = self.secili()
        self.agac.delete(*self.agac.get_children())
        for iid, degerler, etiketler in satirlar:
            self.agac.insert("", "end", iid=iid, values=degerler, tags=etiketler)
        if secili and self.agac.exists(secili):
            self.agac.selection_set(secili)
            self.agac.see(secili)

    def secili(self) -> str | None:
        s = self.agac.selection()
        return s[0] if s else None


# ---------------------------------------------------------------------------
class AySecici(ctk.CTkFrame):
    """Ay + yıl seçimi (uzun açılır liste yerine iki kısa liste)."""

    def __init__(self, ust, deger: int, *, yillar: range | None = None, degisince: Callable[[], None] | None = None,
                 bos_olabilir: bool = False):
        super().__init__(ust, fg_color="transparent")
        self._degisince = degisince
        y, _ = ayh.yil_ay(deger)
        self.yillar = yillar or range(min(y, 2026) - 1, max(y, 2027) + 15)
        bos = ["—"] if bos_olabilir else []
        self.ay_m = ctk.CTkOptionMenu(self, values=bos + ayh.AY_ADLARI, width=110, command=self._degisti,
                                      font=yazi(), dropdown_font=yazi())
        self.yil_m = ctk.CTkOptionMenu(self, values=[str(v) for v in self.yillar], width=80, command=self._degisti,
                                       font=yazi(), dropdown_font=yazi())
        self.ay_m.pack(side="left")
        self.yil_m.pack(side="left", padx=(6, 0))
        self.ayarla(deger)

    def _degisti(self, _=None):
        if self._degisince:
            self._degisince()

    def ayarla(self, deger: int | None) -> None:
        if deger is None:
            self.ay_m.set("—")
            return
        y, m = ayh.yil_ay(deger)
        if y not in self.yillar:
            self.yillar = range(min(y, self.yillar.start), max(y + 1, self.yillar.stop))
            self.yil_m.configure(values=[str(v) for v in self.yillar])
        self.ay_m.set(ayh.AY_ADLARI[m - 1])
        self.yil_m.set(str(y))

    def deger(self) -> int | None:
        if self.ay_m.get() == "—":
            return None
        return ayh.ay(int(self.yil_m.get()), ayh.AY_ADLARI.index(self.ay_m.get()) + 1)

    def etkin(self, acik: bool) -> None:
        durum = "normal" if acik else "disabled"
        self.ay_m.configure(state=durum)
        self.yil_m.configure(state=durum)


# ---------------------------------------------------------------------------
@dataclass
class Alan:
    anahtar: str
    etiket: str
    tur: str = "metin"  # metin | tutar | sayi | tarih | ay | ay_bos | secim | onay | yazilabilir
    varsayilan: Any = None
    secenekler: list[tuple[str, Any]] = field(default_factory=list)  # (görünen, değer)
    ipucu: str = ""


class FormPenceresi(ctk.CTkToplevel):
    """Alan listesinden form üretir. Enter kaydeder, Esc kapatır.

    ``kaydet(degerler)`` hata fırlatırsa form açık kalır, hata altta gösterilir.
    """

    def __init__(self, ust, baslik: str, alanlar: list[Alan], kaydet: Callable[[dict], None], *,
                 degisince: Callable[["FormPenceresi", str], None] | None = None, bugun: date | None = None,
                 aciklama: str = ""):
        super().__init__(ust)
        self.title(baslik)
        self.resizable(False, False)
        self.configure(fg_color=tema.ZEMIN)
        self.alanlar = {a.anahtar: a for a in alanlar}
        self._kaydet = kaydet
        self._degisince = degisince
        self.bugun = bugun or date.today()
        self.giris: dict[str, Any] = {}

        govde = ctk.CTkFrame(self, fg_color=tema.KART_ZEMIN, corner_radius=10)
        govde.pack(fill="both", expand=True, padx=14, pady=14)
        satir = 0
        if aciklama:
            ctk.CTkLabel(govde, text=aciklama, font=yazi(12), text_color=tema.YAZI_IKINCIL, justify="left",
                         wraplength=420).grid(row=satir, column=0, columnspan=2, sticky="w", padx=14, pady=(12, 4))
            satir += 1
        for a in alanlar:
            ctk.CTkLabel(govde, text=a.etiket, font=yazi()).grid(row=satir, column=0, sticky="w", padx=(14, 10), pady=5)
            w = self._alan_olustur(govde, a)
            w.grid(row=satir, column=1, sticky="w", padx=(0, 14), pady=5)
            self.giris[a.anahtar] = w
            satir += 1
            if a.ipucu:
                ctk.CTkLabel(govde, text=a.ipucu, font=yazi(11), text_color=tema.YAZI_IKINCIL, justify="left",
                             wraplength=300).grid(row=satir, column=1, sticky="w", padx=(0, 14))
                satir += 1

        self.hata = ctk.CTkLabel(govde, text="", text_color=tema.KRITIK, font=yazi(12), wraplength=420, justify="left")
        self.hata.grid(row=satir, column=0, columnspan=2, sticky="w", padx=14)
        satir += 1
        dugmeler = ctk.CTkFrame(govde, fg_color="transparent")
        dugmeler.grid(row=satir, column=0, columnspan=2, sticky="e", padx=14, pady=(6, 14))
        ctk.CTkButton(dugmeler, text="Vazgeç (Esc)", fg_color="transparent", text_color=tema.YAZI,
                      border_width=1, border_color=tema.CIZGI, hover_color=tema.ZEMIN, width=110,
                      command=self.destroy).pack(side="left", padx=(0, 8))
        ctk.CTkButton(dugmeler, text="Kaydet (Enter)", width=130, command=self._kaydet_tikla).pack(side="left")

        self.bind("<Return>", lambda e: self._kaydet_tikla())
        self.bind("<KP_Enter>", lambda e: self._kaydet_tikla())
        self.bind("<Escape>", lambda e: self.destroy())
        self.transient(ust.winfo_toplevel())
        self.after(50, self._odakla)

    def _odakla(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass
        ilk = next(iter(self.giris.values()), None)
        if isinstance(ilk, ctk.CTkEntry):
            ilk.focus_set()
            ilk.select_range(0, "end")
        self.lift()

    def _haber(self, anahtar):
        if self._degisince:
            self._degisince(self, anahtar)

    def _alan_olustur(self, ust, a: Alan):
        v = a.varsayilan
        if a.tur in ("metin", "tutar", "sayi", "tarih"):
            w = ctk.CTkEntry(ust, width=260 if a.tur == "metin" else 160, font=yazi())
            if v is not None:
                if a.tur == "tutar":
                    metin = girdi_metni(v)
                elif a.tur == "tarih":
                    metin = tarih_metni(v)
                else:
                    metin = str(v)
                w.insert(0, metin)
            w.bind("<FocusOut>", lambda e, k=a.anahtar: self._haber(k))
            return w
        if a.tur in ("ay", "ay_bos"):
            return AySecici(ust, v if v is not None else ayh.tarihten(self.bugun),
                            bos_olabilir=a.tur == "ay_bos", degisince=lambda k=a.anahtar: self._haber(k))
        if a.tur in ("secim", "yazilabilir"):
            gorunen = [g for g, _ in a.secenekler]
            w = ctk.CTkComboBox(ust, values=gorunen, width=220, font=yazi(), dropdown_font=yazi(),
                                state="readonly" if a.tur == "secim" else "normal",
                                command=lambda _=None, k=a.anahtar: self._haber(k))
            secili = next((g for g, d in a.secenekler if d == v), None)
            if secili is None and a.tur == "yazilabilir" and v:
                secili = str(v)
            if secili is None and gorunen:
                secili = gorunen[0]
            w.set(secili or "")
            return w
        if a.tur == "onay":
            w = ctk.CTkCheckBox(ust, text="", command=lambda k=a.anahtar: self._haber(k))
            if v:
                w.select()
            return w
        raise ValueError(a.tur)

    # Ham değer okuma/yazma (bağımlı alanlar için)
    def ham(self, anahtar: str):
        w = self.giris[anahtar]
        if isinstance(w, AySecici):
            return w.deger()
        if isinstance(w, ctk.CTkCheckBox):
            return bool(w.get())
        return w.get()

    def ham_yaz(self, anahtar: str, deger) -> None:
        w = self.giris[anahtar]
        if isinstance(w, AySecici):
            w.ayarla(deger)
        elif isinstance(w, ctk.CTkEntry):
            w.delete(0, "end")
            w.insert(0, deger)
        elif isinstance(w, ctk.CTkComboBox):
            w.set(deger)

    def etkin(self, anahtar: str, acik: bool) -> None:
        w = self.giris[anahtar]
        if isinstance(w, AySecici):
            w.etkin(acik)
        else:
            w.configure(state="normal" if acik else "disabled")

    def degerler(self) -> dict:
        sonuc = {}
        for k, a in self.alanlar.items():
            w = self.giris[k]
            if a.tur == "metin":
                sonuc[k] = w.get().strip()
            elif a.tur == "tutar":
                sonuc[k] = ayristir(w.get())
            elif a.tur == "sayi":
                sonuc[k] = tamsayi_ayristir(w.get(), en_az=1, ad=a.etiket)
            elif a.tur == "tarih":
                sonuc[k] = tarih_ayristir(w.get(), self.bugun)
            elif a.tur in ("ay", "ay_bos"):
                sonuc[k] = w.deger()
            elif a.tur == "secim":
                g = w.get()
                sonuc[k] = next((d for gg, d in a.secenekler if gg == g), None)
            elif a.tur == "yazilabilir":
                g = w.get().strip()
                sonuc[k] = next((d for gg, d in a.secenekler if gg.casefold() == g.casefold()), g)
            elif a.tur == "onay":
                sonuc[k] = bool(w.get())
        return sonuc

    def _kaydet_tikla(self):
        try:
            self._kaydet(self.degerler())
        except KULLANICI_HATALARI as e:
            self.hata.configure(text=str(e))
            return
        self.destroy()


# ---------------------------------------------------------------------------
class Baslik(ctk.CTkFrame):
    """Ekran başlığı + sağda düğmeler."""

    def __init__(self, ust, metin: str, alt_metin: str = ""):
        super().__init__(ust, fg_color="transparent")
        sol = ctk.CTkFrame(self, fg_color="transparent")
        sol.pack(side="left")
        self.etiket = ctk.CTkLabel(sol, text=metin, font=yazi(22, True), text_color=tema.YAZI)
        self.etiket.pack(anchor="w")
        if alt_metin:
            ctk.CTkLabel(sol, text=alt_metin, font=yazi(12), text_color=tema.YAZI_IKINCIL,
                         justify="left").pack(anchor="w")
        self.sag = ctk.CTkFrame(self, fg_color="transparent", width=1, height=1)
        self.sag.pack(side="right")

    def dugme(self, metin: str, komut, *, ikincil: bool = False) -> ctk.CTkButton:
        if ikincil:
            b = ctk.CTkButton(self.sag, text=metin, command=komut, fg_color="transparent", text_color=tema.YAZI,
                              border_width=1, border_color=tema.CIZGI, hover_color=tema.CIZGI, width=100)
        else:
            b = ctk.CTkButton(self.sag, text=metin, command=komut, width=100)
        b.pack(side="left", padx=(8, 0))
        return b


class OzetKutusu(ctk.CTkFrame):
    """Büyük tek rakam (KPI) kutusu."""

    def __init__(self, ust, etiket: str):
        super().__init__(ust, fg_color=tema.KART_ZEMIN, corner_radius=10)
        ctk.CTkLabel(self, text=etiket, font=yazi(12), text_color=tema.YAZI_IKINCIL).pack(anchor="w", padx=16, pady=(12, 0))
        self.deger = ctk.CTkLabel(self, text="—", font=yazi(24, True), text_color=tema.YAZI)
        self.deger.pack(anchor="w", padx=16)
        self.alt = ctk.CTkLabel(self, text="", font=yazi(11), text_color=tema.YAZI_IKINCIL, justify="left")
        self.alt.pack(anchor="w", padx=16, pady=(0, 12))

    def ayarla(self, deger: str, alt: str = "", renk: str | None = None):
        self.deger.configure(text=deger, text_color=renk or tema.YAZI)
        self.alt.configure(text=alt)
