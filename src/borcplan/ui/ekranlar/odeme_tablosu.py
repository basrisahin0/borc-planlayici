from __future__ import annotations

import customtkinter as ctk

from ...core import ay as ayh
from ...core.hesap import DOKUM_SIRASI, ay_dokumu, hesapla
from ...core.para import bicimle
from .. import tema
from ..bilesenler import Baslik, Sutun, Tablo, yazi
from ..ekran import Ekran, etiket_eksi, tl


def kt(k: int) -> str:
    """Plan tablosu için kısa tutar: kuruşsuz, sıfır yerine tire."""
    return "—" if k == 0 else bicimle(k, kurussuz=True)

TURE_GORE = "Türe göre"
KARTA_GORE = "Karta göre"


class AyDetayi(ctk.CTkToplevel):
    """Bir ayın türe göre gruplanmış dökümü."""

    def __init__(self, ekran: Ekran, a: int):
        super().__init__(ekran)
        self.title(f"{ayh.ad(a)} dökümü")
        self.configure(fg_color=tema.ZEMIN)
        self.geometry("680x660")
        veri = ekran.depo.veri()
        satirlar = ay_dokumu(veri, a)
        s = hesapla(veri, bitis_ay=a).satir(a)
        ctk.CTkLabel(self, text=ayh.ad(a), font=yazi(18, True)).pack(anchor="w", padx=16, pady=(14, 0))
        if s:
            ctk.CTkLabel(self, text=f"Gelir {bicimle(s.gelir)} − Ödeme {bicimle(s.odeme)} = Kalan {bicimle(s.kalan)}",
                         text_color=tema.KRITIK if s.kalan < 0 else tema.YAZI_IKINCIL).pack(anchor="w", padx=16)
        t = Tablo(self, [Sutun("ad", "Kalem", 280, esnek=True), Sutun("yer", "Kart / yer", 150),
                         Sutun("tutar", "Tutar", 130, "e")], yukseklik=16)
        t.pack(fill="both", expand=True, padx=16, pady=12)
        liste = []
        for grup in DOKUM_SIRASI:
            kalemler = [d for d in satirlar if d.grup == grup]
            if not kalemler:
                continue
            liste.append((f"g-{grup}", [grup, "", tl(sum(d.tutar for d in kalemler))], ("toplam",)))
            for i, d in enumerate(kalemler):
                liste.append((f"{grup}-{i}", ["    " + d.ad, d.yer, tl(d.tutar)], ()))
        t.doldur(liste)
        self.bind("<Escape>", lambda e: self.destroy())
        self.transient(ekran.winfo_toplevel())
        self.after(50, self.lift)


class OdemeTablosuEkrani(Ekran):
    baslik = "Ödeme tablosu"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        self.ust = Baslik(self, "Ödeme tablosu", "")
        self.ust.pack(fill="x", pady=(0, 6))
        self.gorunum = ctk.CTkSegmentedButton(self.ust.sag, values=[TURE_GORE, KARTA_GORE],
                                              command=lambda _: self._gorunum_degisti(), selected_color=tema.VURGU)
        self.gorunum.set(TURE_GORE)
        self.gorunum.pack(side="left", padx=(0, 10))
        self.kapsam = ctk.CTkSegmentedButton(self.ust.sag, values=["12 ay", "Tümü"], command=lambda _: self.yenile(),
                                             selected_color=tema.VURGU)
        self.kapsam.set("12 ay")
        self.kapsam.pack(side="left")
        self.aciklama = ctk.CTkLabel(self, text="", font=yazi(12), text_color=tema.YAZI_IKINCIL, justify="left",
                                     wraplength=1000)
        self.aciklama.pack(anchor="w", pady=(0, 8))
        self.kutu = ctk.CTkFrame(self, fg_color="transparent")
        self.kutu.pack(fill="both", expand=True)
        self.tablo = None
        self._imza = None

    def _gorunum_degisti(self):
        self._imza = None
        self.yenile()

    def _tablo_kur(self, sutunlar: list[Sutun]):
        if self.tablo is not None:
            self.tablo.destroy()
        self.tablo = Tablo(self.kutu, sutunlar, cift_tik=self._detay, yukseklik=16)
        self.tablo.pack(fill="both", expand=True)

    def _detay(self, iid):
        if iid.isdigit():
            AyDetayi(self, int(iid))

    def yenile(self):
        veri = self.depo.veri()
        p = hesapla(veri)
        bas = self.gecerli_ay()
        satirlar = [s for s in p.satirlar if s.ay >= bas]
        if self.kapsam.get() == "12 ay":
            satirlar = satirlar[:12]
        if self.gorunum.get() == TURE_GORE:
            self._ture_gore(satirlar, p)
        else:
            self._karta_gore(satirlar, veri.kartlar, p)
        alt = f"Borçsuz ay: {ayh.ad(p.borcsuz_ay)}" if p.borcsuz_ay else "Borç yok"
        self.ust.etiket.configure(text=f"Ödeme tablosu · {alt}")

    # ---- türe göre ------------------------------------------------------
    def _ture_gore(self, satirlar, p):
        devreden_var = any(s.devreden_borc for s in satirlar)
        n = 92
        sutunlar = [Sutun("ay", "Ay", 118, esnek=True), Sutun("gelir", "Gelir", n, "e", True),
                    Sutun("taksit", "Taksitler", n, "e", True), Sutun("harcama", "Harcamalar", n + 14, "e", True),
                    Sutun("sabit", "Sabit gider", n + 10, "e", True)]
        if devreden_var:
            sutunlar.append(Sutun("devreden", "Devreden", n, "e", True))
        sutunlar += [Sutun("odeme", "Ödeme", n, "e", True), Sutun("kalan", "Kalan", n, "e", True),
                     Sutun("birikim", "Birikim", n + 6, "e", True), Sutun("borc", "Kalan borç", n + 6, "e", True)]
        imza = (TURE_GORE, devreden_var)
        if imza != self._imza:
            self._tablo_kur(sutunlar)
            self._imza = imza
        self.aciklama.configure(text=(
            "Taksitler: kart ve kredi taksitleri (önceden borçlandığınız, her ay düzenli giden).  "
            "Harcamalar: tek tek girdiğiniz gündelik harcamalar (kartla ve nakit).  "
            "Sabit gider: kira, fatura gibi kart dışı giderler."
            + ("  Devreden: kartlardaki, programa tek tek girilmemiş eski harcamalar (yalnız ilk ay)."
               if devreden_var else "")
            + "  Döküm için satıra çift tıklayın."))
        liste = []
        t = dict(gelir=0, taksit=0, harcama=0, sabit=0, devreden=0, odeme=0, kalan=0)
        for s in satirlar:
            t["gelir"] += s.gelir
            t["taksit"] += s.taksit_odemesi
            t["harcama"] += s.gundelik_harcama
            t["sabit"] += s.sabit_gider
            t["devreden"] += s.devreden_borc
            t["odeme"] += s.odeme
            t["kalan"] += s.kalan
            degerler = [ayh.ad(s.ay), kt(s.gelir), kt(s.taksit_odemesi), kt(s.gundelik_harcama), kt(s.sabit_gider)]
            if devreden_var:
                degerler.append(kt(s.devreden_borc))
            degerler += [kt(s.odeme), kt(s.kalan), kt(s.birikim), kt(s.kalan_borc)]
            liste.append((str(s.ay), degerler, etiket_eksi(s.kalan) + (("vurgu",) if s.ay == p.borcsuz_ay else ())))
        if satirlar:
            toplam = ["Toplam", kt(t["gelir"]), kt(t["taksit"]), kt(t["harcama"]), kt(t["sabit"])]
            if devreden_var:
                toplam.append(kt(t["devreden"]))
            toplam += [kt(t["odeme"]), kt(t["kalan"]), "", ""]
            liste.append(("toplam", toplam, ("toplam",)))
        self.tablo.doldur(liste)

    # ---- karta göre -----------------------------------------------------
    def _karta_gore(self, satirlar, kartlar, p):
        imza = (KARTA_GORE, tuple((k.id, k.ad) for k in kartlar))
        if imza != self._imza:
            n = 92
            sutunlar = [Sutun("ay", "Ay", 118, esnek=True), Sutun("gelir", "Gelir", n, "e", True)]
            sutunlar += [Sutun(f"k{k.id}", k.ad, n, "e", True) for k in kartlar]
            sutunlar += [Sutun("disi", "Kart dışı", n, "e", True), Sutun("odeme", "Ödeme", n, "e", True),
                         Sutun("kalan", "Kalan", n, "e", True), Sutun("birikim", "Birikim", n + 6, "e", True),
                         Sutun("borc", "Kalan borç", n + 6, "e", True)]
            self._tablo_kur(sutunlar)
            self._imza = imza
        self.aciklama.configure(text="Her kartın o ayın 1'inde ödenecek ekstresi (taksitler + harcamalar). "
                                     "Kart dışı: kredi taksitleri, sabit giderler ve nakit harcamalar.")
        liste = []
        toplam = {"gelir": 0, "disi": 0, "odeme": 0, "kalan": 0}
        kart_toplam = {k.id: 0 for k in kartlar}
        for s in satirlar:
            disi = s.kart_disi + s.erken_odeme
            for k in kartlar:
                kart_toplam[k.id] += s.kart_ekstreleri.get(k.id, 0)
            toplam["gelir"] += s.gelir
            toplam["disi"] += disi
            toplam["odeme"] += s.odeme
            toplam["kalan"] += s.kalan
            liste.append((str(s.ay), [ayh.ad(s.ay), kt(s.gelir)] + [kt(s.kart_ekstreleri.get(k.id, 0)) for k in kartlar]
                          + [kt(disi), kt(s.odeme), kt(s.kalan), kt(s.birikim), kt(s.kalan_borc)],
                          etiket_eksi(s.kalan) + (("vurgu",) if s.ay == p.borcsuz_ay else ())))
        if satirlar:
            liste.append(("toplam", ["Toplam", kt(toplam["gelir"])] + [kt(kart_toplam[k.id]) for k in kartlar]
                          + [kt(toplam["disi"]), kt(toplam["odeme"]), kt(toplam["kalan"]), "", ""], ("toplam",)))
        self.tablo.doldur(liste)

