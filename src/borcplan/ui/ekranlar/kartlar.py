from __future__ import annotations

from ...core import ay as ayh
from ...core.modeller import Kart
from ..bilesenler import Alan, Baslik, FormPenceresi, Sutun
from ..ekran import Ekran, ListeBolumu, tl


class KartlarEkrani(Ekran):
    baslik = "Kartlar"

    def __init__(self, ust, uyg):
        super().__init__(ust, uyg)
        Baslik(self, "Kartlar", "Kredi kartlarınız ve ilk ekstreye girecek borçları").pack(fill="x", pady=(0, 12))
        self.liste = ListeBolumu(
            self,
            [Sutun("ad", "Kart", 260, esnek=True), Sutun("borc", "Başlangıç borcu", 180, "e"),
             Sutun("taksit", "Taksit sayısı", 120, "e"), Sutun("aylik", "Bu ayki taksitleri", 180, "e")],
            ekle=self.ekle, duzenle=self.duzenle, sil=self.sil,
            silme_sorusu=lambda iid: "Bu kart silinsin mi?",
            ust_not=(f"Başlangıç borcu: ilk ekstreye ({ayh.ad(self.depo.baslangic_ay())}) girecek, programa tek tek "
                     "GİRMEDİĞİNİZ harcamaların toplamıdır; taksitler HARİÇ. Taksitleri 'Taksitler' ekranına, "
                     "bundan sonraki harcamaları 'Harcamalar'a girin; böylece hiçbir şey iki kez sayılmaz."),
        )
        self.liste.pack(fill="both", expand=True)

    def yenile(self):
        ilk = self.depo.baslangic_ay()
        taksitler = self.depo.taksitler()
        satirlar = []
        for k in self.depo.kartlar():
            ts = [t for t in taksitler if t.kart_id == k.id]
            aylik = sum(t.odeme(self.gecerli_ay()) for t in ts)
            satirlar.append((str(k.id), [k.ad, tl(k.baslangic_borcu), len(ts), tl(aylik)], ()))
        self.liste.tablo.doldur(satirlar)
        self.liste.ozet.configure(text=f"İlk ekstre: {ayh.ad(ilk)}")

    def _form(self, kart: Kart | None):
        alanlar = [
            Alan("ad", "Kart adı", "metin", kart.ad if kart else ""),
            Alan("borc", "Başlangıç borcu (₺)", "tutar", kart.baslangic_borcu if kart else 0,
                 ipucu="Şu ana kadar karta yansımış ama programa tek tek girmediğiniz harcamalar. "
                       "Taksitleri ve programa girdiğiniz harcamaları buraya eklemeyin."),
        ]

        def kaydet(d):
            if kart:
                self.depo.kart_guncelle(Kart(kart.id, d["ad"], d["borc"]))
            else:
                self.depo.kart_ekle(d["ad"], d["borc"])
            self.uyg.veri_degisti()

        FormPenceresi(self, "Kartı düzenle" if kart else "Yeni kart", alanlar, kaydet, bugun=self.bugun())

    def ekle(self):
        self._form(None)

    def duzenle(self, iid):
        kart = next(k for k in self.depo.kartlar() if k.id == int(iid))
        self._form(kart)

    def sil(self, iid):
        if self.guvenli(lambda: self.depo.kart_sil(int(iid))):
            self.uyg.veri_degisti()
