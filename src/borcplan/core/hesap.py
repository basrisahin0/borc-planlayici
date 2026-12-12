"""Aylık nakit akışı, birikim ve kalan borç hesabı.

Bir "ay" o ayın 1'inde başlar:

    + o ayın maaşı + o ayın ek gelirleri
    - her kartın o ayın 1'indeki ekstresi
        (önceki ayın 2'sinden bu ayın 1'ine kadarki harcamalar
         + o aya düşen taksitler
         + yalnız ilk ayda kartın başlangıç borcu)
    - o ayın kart dışı taksitleri, giderleri ve nakit harcamaları
    = ay sonu kalan  -> birikime eklenir (eksiyse birikimden düşer)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from . import ay as ayh
from .modeller import Kalem, Maas, Taksit, Veri

# taksit_id -> {ay: tutar}
TaksitPlani = dict[int, dict[int, int]]


@dataclass
class AySatiri:
    ay: int
    maas: int = 0
    ek_gelir: int = 0
    kart_ekstreleri: dict[int, int] = field(default_factory=dict)  # kart_id -> tutar
    kart_disi_taksit: int = 0
    kart_disi_gider: int = 0
    nakit_harcama: int = 0
    erken_odeme: int = 0
    # Kart ekstrelerinin türe göre ayrımı (kart_ekstreleri toplamına eşittir)
    kart_taksit: int = 0
    kart_harcama: int = 0
    devreden_borc: int = 0  # yalnız ilk ay: kartların başlangıç borcu
    birikim: int = 0  # ay sonu birikim
    kalan_borc: int = 0  # bu ayın ödemelerinden sonra kalan taksit borcu

    @property
    def gelir(self) -> int:
        return self.maas + self.ek_gelir

    # ---- türe göre ödemeler (toplamları odeme'ye eşittir) -----------------
    @property
    def taksit_odemesi(self) -> int:
        """Kart ve kart dışı (kredi vb.) taksitler + erken kapatma ödemeleri."""
        return self.kart_taksit + self.kart_disi_taksit + self.erken_odeme

    @property
    def gundelik_harcama(self) -> int:
        """Tek tek girilen harcamalar (kartla ve nakit)."""
        return self.kart_harcama + self.nakit_harcama

    @property
    def sabit_gider(self) -> int:
        """Kart dışı giderler: kira, aidat, faturalar vb."""
        return self.kart_disi_gider

    @property
    def kart_toplam(self) -> int:
        return sum(self.kart_ekstreleri.values())

    @property
    def kart_disi(self) -> int:
        return self.kart_disi_taksit + self.kart_disi_gider + self.nakit_harcama

    @property
    def odeme(self) -> int:
        return self.kart_toplam + self.kart_disi + self.erken_odeme

    @property
    def kalan(self) -> int:
        return self.gelir - self.odeme


@dataclass
class Projeksiyon:
    satirlar: list[AySatiri]
    baslangic_borcu: int  # ilk ay ödemesinden önce toplam borç
    borcsuz_ay: int | None  # son borç ödemesinin yapıldığı ay; borç yoksa None
    kapsam_disi_harcama: int = 0  # başlangıçtan önceki ekstreye düşen, sayılmayan harcama adedi

    def satir(self, a: int) -> AySatiri | None:
        for s in self.satirlar:
            if s.ay == a:
                return s
        return None

    @property
    def ilk_ay(self) -> int:
        return self.satirlar[0].ay

    @property
    def son_ay(self) -> int:
        return self.satirlar[-1].ay


def varsayilan_plan(taksitler: list[Taksit]) -> TaksitPlani:
    plan: TaksitPlani = {}
    for t in taksitler:
        plan[t.id] = {a: t.aylik for a in range(t.ilk_ay, t.ilk_ay + t.sayi)}
    return plan


def maas_ay(maaslar: list[Maas], a: int) -> int:
    """O ay geçerli maaş: geçerlilik ayı en geç olan (aynı aysa son eklenen)."""
    gecerli = [m for m in maaslar if m.gecerli_ay <= a]
    if not gecerli:
        return 0
    return max(gecerli, key=lambda m: (m.gecerli_ay, m.id)).tutar


def _kalem_toplam(kalemler: list[Kalem], tur: str, a: int) -> int:
    return sum(k.tutar_ay(a) for k in kalemler if k.tur == tur)


def son_veri_ayi(veri: Veri) -> int:
    """Verideki herhangi bir kaydın etkilediği en geç ay."""
    son = veri.baslangic_ay
    for t in veri.taksitler:
        son = max(son, t.son_ay)
    for h in veri.harcamalar:
        son = max(son, ayh.ekstre_ayi(h.tarih) if h.kart_id is not None else ayh.tarihten(h.tarih))
    for k in veri.kalemler:
        son = max(son, k.bitis_ay if (k.tekrarli and k.bitis_ay is not None) else k.baslangic_ay)
    for m in veri.maaslar:
        son = max(son, m.gecerli_ay)
    return son


def hesapla(
    veri: Veri,
    *,
    en_az_ay: int = 12,
    bitis_ay: int | None = None,
    plan: TaksitPlani | None = None,
    ek_odemeler: dict[int, int] | None = None,
) -> Projeksiyon:
    """Başlangıç ayından itibaren ay ay projeksiyon üretir.

    ``plan`` verilirse taksit ödemeleri ondan okunur (erken kapatma senaryosu).
    ``ek_odemeler`` o aylarda yapılan fazladan borç ödemeleridir.
    """
    bas = veri.baslangic_ay
    if plan is None:
        plan = varsayilan_plan(veri.taksitler)
    ek_odemeler = ek_odemeler or {}

    son = max(bas + en_az_ay - 1, son_veri_ayi(veri))
    for odemeler in plan.values():
        if odemeler:
            son = max(son, max(odemeler))
    if bitis_ay is not None:
        son = max(son, bitis_ay)

    kart_idleri = [k.id for k in veri.kartlar]
    taksit_karti = {t.id: t.kart_id for t in veri.taksitler}

    # Ay bazında taksit ödemeleri
    kart_taksit: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    disi_taksit: dict[int, int] = defaultdict(int)
    borc_odemesi: dict[int, int] = defaultdict(int)  # ay -> o ay ödenen taksit (planlı)
    for tid, odemeler in plan.items():
        kid = taksit_karti.get(tid)
        for a, tutar in odemeler.items():
            if a < bas:
                continue
            borc_odemesi[a] += tutar
            if kid is None:
                disi_taksit[a] += tutar
            else:
                kart_taksit[a][kid] += tutar

    # Harcamalar
    kart_harcama: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    nakit: dict[int, int] = defaultdict(int)
    kapsam_disi = 0
    for h in veri.harcamalar:
        if h.kart_id is None:
            a = ayh.tarihten(h.tarih)
            if a < bas:
                kapsam_disi += 1
                continue
            nakit[a] += h.tutar
        else:
            a = ayh.ekstre_ayi(h.tarih)
            if a < bas:
                kapsam_disi += 1
                continue
            kart_harcama[a][h.kart_id] += h.tutar

    baslangic_kart_borcu = sum(k.baslangic_borcu for k in veri.kartlar)
    toplam_taksit = sum(sum(v for a, v in o.items() if a >= bas) for o in plan.values())
    toplam_taksit += sum(v for a, v in ek_odemeler.items() if a >= bas)
    toplam_borc = baslangic_kart_borcu + toplam_taksit

    satirlar: list[AySatiri] = []
    birikim = 0
    kalan_taksit = toplam_taksit
    son_borc_ayi: int | None = None
    for a in range(bas, son + 1):
        s = AySatiri(ay=a)
        s.maas = maas_ay(veri.maaslar, a)
        s.ek_gelir = _kalem_toplam(veri.kalemler, "gelir", a)
        ekstreler = {}
        for kid in kart_idleri:
            tutar = kart_harcama[a].get(kid, 0) + kart_taksit[a].get(kid, 0)
            if a == bas:
                tutar += next(k.baslangic_borcu for k in veri.kartlar if k.id == kid)
            ekstreler[kid] = tutar
        # Silinmiş/bilinmeyen karta bağlı kayıtlar kaybolmasın
        for kid in set(kart_harcama[a]) | set(kart_taksit[a]):
            if kid not in ekstreler:
                ekstreler[kid] = kart_harcama[a].get(kid, 0) + kart_taksit[a].get(kid, 0)
        s.kart_ekstreleri = ekstreler
        s.kart_taksit = sum(kart_taksit[a].values())
        s.kart_harcama = sum(kart_harcama[a].values())
        s.devreden_borc = baslangic_kart_borcu if a == bas else 0
        s.kart_disi_taksit = disi_taksit.get(a, 0)
        s.kart_disi_gider = _kalem_toplam(veri.kalemler, "gider", a)
        s.nakit_harcama = nakit.get(a, 0)
        s.erken_odeme = ek_odemeler.get(a, 0)

        kalan_taksit -= borc_odemesi.get(a, 0) + s.erken_odeme
        s.kalan_borc = kalan_taksit
        if borc_odemesi.get(a, 0) > 0 or s.erken_odeme > 0 or (a == bas and baslangic_kart_borcu > 0):
            son_borc_ayi = a

        birikim += s.kalan
        s.birikim = birikim
        satirlar.append(s)

    return Projeksiyon(
        satirlar=satirlar,
        baslangic_borcu=toplam_borc,
        borcsuz_ay=son_borc_ayi if toplam_borc > 0 else None,
        kapsam_disi_harcama=kapsam_disi,
    )


@dataclass
class KategoriOzeti:
    kategoriler: dict[str, int]  # büyükten küçüğe sıralı
    zorunlu: int
    keyfi: int

    @property
    def toplam(self) -> int:
        return self.zorunlu + self.keyfi


def kategori_dagilimi(veri: Veri, ilk_ay: int, son_ay: int, *, sabit_dahil: bool = True) -> KategoriOzeti:
    """Tarihi verilen aylar arasında olan harcamaların (ve istenirse sabit giderlerin) dağılımı.

    Taksitler dahil değildir (onlar geçmişte yapılmış alışverişlerdir).
    """
    kat: dict[str, int] = defaultdict(int)
    zorunlu = keyfi = 0
    for h in veri.harcamalar:
        if ilk_ay <= ayh.tarihten(h.tarih) <= son_ay:
            kat[h.kategori or "Diğer"] += h.tutar
            if h.zorunlu:
                zorunlu += h.tutar
            else:
                keyfi += h.tutar
    for k in veri.kalemler:
        if k.tur != "gider" or not sabit_dahil:
            continue
        for a in range(ilk_ay, son_ay + 1):
            t = k.tutar_ay(a)
            if t:
                kat[k.kategori or "Diğer"] += t
                if k.zorunlu:
                    zorunlu += t
                else:
                    keyfi += t
    sirali = dict(sorted(kat.items(), key=lambda kv: (-kv[1], kv[0])))
    return KategoriOzeti(sirali, zorunlu, keyfi)


GELIR = "Gelir"
TAKSITLER = "Taksitler"
HARCAMALAR = "Gündelik harcamalar"
SABIT = "Sabit giderler"
DEVREDEN = "Devreden kart borcu"
DOKUM_SIRASI = [GELIR, TAKSITLER, HARCAMALAR, SABIT, DEVREDEN]


@dataclass(frozen=True)
class DokumSatiri:
    grup: str  # GELIR, TAKSITLER, HARCAMALAR, SABIT ya da DEVREDEN
    ad: str
    tutar: int
    yer: str = ""  # kart adı / "Kart dışı" / "Nakit"


def ay_dokumu(veri: Veri, a: int) -> list[DokumSatiri]:
    """Bir ayın gelir ve ödemelerinin türe göre kalem kalem dökümü (varsayılan plana göre)."""
    satirlar: list[DokumSatiri] = []
    maas = maas_ay(veri.maaslar, a)
    if maas:
        satirlar.append(DokumSatiri(GELIR, "Maaş", maas))
    for k in veri.kalemler:
        if k.tur == "gelir" and k.tutar_ay(a):
            satirlar.append(DokumSatiri(GELIR, k.ad, k.tutar_ay(a)))
    if a < veri.baslangic_ay:
        return satirlar

    kart_adi = {k.id: k.ad for k in veri.kartlar}
    for t in sorted(veri.taksitler, key=lambda t: (t.kart_id is None, t.kart_id or 0, t.ad)):
        if t.odeme(a):
            yer = "Kart dışı" if t.kart_id is None else kart_adi.get(t.kart_id, "?")
            satirlar.append(DokumSatiri(TAKSITLER, f"{t.ad} ({a - t.ilk_ay + 1}/{t.sayi})", t.aylik, yer))

    gruplar: dict[int | None, list] = {}
    for h in veri.harcamalar:
        ay_h = ayh.ekstre_ayi(h.tarih) if h.kart_id is not None else ayh.tarihten(h.tarih)
        if ay_h == a:
            gruplar.setdefault(h.kart_id, []).append(h)
    for kid in sorted(gruplar, key=lambda k: (k is None, k or 0)):
        hs = gruplar[kid]
        yer = "Nakit" if kid is None else kart_adi.get(kid, "?")
        satirlar.append(DokumSatiri(HARCAMALAR, f"{len(hs)} harcama", sum(h.tutar for h in hs), yer))

    for k in veri.kalemler:
        if k.tur == "gider" and k.tutar_ay(a):
            satirlar.append(DokumSatiri(SABIT, k.ad, k.tutar_ay(a), "Kart dışı"))

    if a == veri.baslangic_ay:
        for kart in veri.kartlar:
            if kart.baslangic_borcu:
                satirlar.append(DokumSatiri(DEVREDEN, "Başlangıç borcu", kart.baslangic_borcu, kart.ad))
    return satirlar
