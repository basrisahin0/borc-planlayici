from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.hesap import ay_dokumu, hesapla
from ...core.para import bicimle
from .. import tema
from ..bilesenler import Baslik, Sutun, Tablo, yazi
from ..ekran import Ekran, etiket_eksi, tl


class AyDetayi(ctk.CTkToplevel):
    def __init__(self, ekran: Ekran, a: int):
        super().__init__(ekran)
        self.title(f"{ayh.ad(a)} dökümü")
        self.configure(fg_color=tema.ZEMIN)
        self.geometry("620x520")
        veri = ekran.depo.veri()
        satirlar = ay_dokumu(veri, a)
        s = hesapla(veri, bitis_ay=a).satir(a)
        ctk.CTkLabel(self, text=f"{ayh.ad(a)}", font=yazi(18, True)).pack(anchor="w", padx=16, pady=(14, 0))
        if s:
            ctk.CTkLabel(self, text=f"Gelir {bicimle(s.gelir)} − Ödeme {bicimle(s.odeme)} = Kalan {bicimle(s.kalan)}",
                         text_color=tema.KRITIK if s.kalan < 0 else tema.YAZI_IKINCIL).pack(anchor="w", padx=16)
        t = Tablo(self, [Sutun("grup", "Grup", 150), Sutun("ad", "Kalem", 280, esnek=True),
                         Sutun("tutar", "Tutar", 130, "e")], yukseklik=14)
        t.pack(fill="both", expand=True, padx=16, pady=12)
        satir_listesi = []
        grup_toplam: dict[str, int] = {}
        for i, d in enumerate(satirlar):
            satir_listesi.append((str(i), [d.grup, d.ad, tl(d.tutar)], ()))
            grup_toplam[d.grup] = grup_toplam.get(d.grup, 0) + d.tutar
        for g, toplam in grup_toplam.items():
            satir_listesi.append((f"t-{g}", [g, "Toplam", tl(toplam)], ("toplam",)))
        t.doldur(satir_listesi)
        self.bind("<Escape>", lambda e: self.destroy())
        self.transient(ekran.winfo_toplevel())
        self.after(50, self.lift)


class OdemeTablosuEkrani(Ekran):
    baslik = "Ödeme tablosu"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        self.ust = Baslik(self, "Ödeme tablosu", "Ayların 1'indeki gelir ve ödemeler. Döküm için satıra çift tıklayın.")
        self.ust.pack(fill="x", pady=(0, 10))
        self.kapsam = ctk.CTkSegmentedButton(self.ust.sag, values=["12 ay", "Tümü"], command=lambda _: self.yenile(),
                                             selected_color=tema.VURGU)
        self.kapsam.set("12 ay")
        self.kapsam.pack(side="left")
        self.kutu = ctk.CTkFrame(self, fg_color="transparent")
        self.kutu.pack(fill="both", expand=True)
        self.tablo = None
        self._kart_imzasi = None

    def _tablo_kur(self, kartlar):
        if self.tablo is not None:
            self.tablo.destroy()
        sutunlar = [Sutun("ay", "Ay", 115, esnek=True), Sutun("gelir", "Gelir", 100, "e", True)]
        sutunlar += [Sutun(f"k{k.id}", k.ad, 100, "e", True) for k in kartlar]
        sutunlar += [Sutun("disi", "Kart dışı", 100, "e", True), Sutun("odeme", "Ödeme", 105, "e", True),
                     Sutun("kalan", "Kalan", 100, "e", True), Sutun("birikim", "Birikim", 110, "e", True),
                     Sutun("borc", "Kalan borç", 105, "e", True)]
        self.tablo = Tablo(self.kutu, sutunlar, cift_tik=self._detay, yukseklik=16)
        self.tablo.pack(fill="both", expand=True)

    def _detay(self, iid):
        if iid.isdigit():
            AyDetayi(self, int(iid))

    def yenile(self):
        veri = self.depo.veri()
        kartlar = veri.kartlar
        imza = tuple((k.id, k.ad) for k in kartlar)
        if imza != self._kart_imzasi:
            self._tablo_kur(kartlar)
            self._kart_imzasi = imza
        p = hesapla(veri)
        bas = self.gecerli_ay()
        satirlar = [s for s in p.satirlar if s.ay >= bas]
        if self.kapsam.get() == "12 ay":
            satirlar = satirlar[:12]
        liste = []
        toplam = {"gelir": 0, "disi": 0, "odeme": 0, "kalan": 0}
        kart_toplam = {k.id: 0 for k in kartlar}
        for s in satirlar:
            ekstra = s.kart_disi + s.erken_odeme
            for k in kartlar:
                kart_toplam[k.id] += s.kart_ekstreleri.get(k.id, 0)
            toplam["gelir"] += s.gelir
            toplam["disi"] += ekstra
            toplam["odeme"] += s.odeme
            toplam["kalan"] += s.kalan
            liste.append((str(s.ay), [ayh.ad(s.ay), tl(s.gelir)] + [tl(s.kart_ekstreleri.get(k.id, 0)) for k in kartlar]
                          + [tl(ekstra), tl(s.odeme), tl(s.kalan), tl(s.birikim), tl(s.kalan_borc)],
                          etiket_eksi(s.kalan) + (("vurgu",) if s.ay == p.borcsuz_ay else ())))
        if satirlar:
            liste.append(("toplam", ["Toplam", tl(toplam["gelir"])] + [tl(kart_toplam[k.id]) for k in kartlar]
                          + [tl(toplam["disi"]), tl(toplam["odeme"]), tl(toplam["kalan"]), "", ""], ("toplam",)))
        self.tablo.doldur(liste)
        alt = f"Borçsuz ay: {ayh.ad(p.borcsuz_ay)}" if p.borcsuz_ay else "Borç yok"
        self.ust.etiket.configure(text=f"Ödeme tablosu · {alt}")
