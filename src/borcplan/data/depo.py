"""SQLite deposu: tablolar, şema göçleri ve ekle/düzenle/sil işlemleri.

Tutarlar INTEGER (kuruş), aylar 'YYYY-MM', tarihler 'YYYY-MM-DD' metni
olarak saklanır. Şema değişirken önce otomatik yedek alınır, sonra
GOCLER listesindeki adımlar sırayla uygulanır; eski veriler korunur.
"""

from __future__ import annotations

import shutil
import sqlite3
from datetime import date, datetime
from pathlib import Path

from ..core import ay as ayh
from ..core.modeller import Harcama, Kalem, Kart, Maas, Taksit, Veri

VARSAYILAN_BASLANGIC = "2027-01"
VARSAYILAN_KATEGORILER = [
    "Market", "Faturalar", "Ulaşım", "Yemek", "Sağlık", "Giyim",
    "Ev", "Eğitim", "Eğlence", "Abonelik", "Diğer",
]

# Her eleman bir şema sürümüne geçişi anlatır. Sıra değişmez, sadece eklenir.
GOCLER: list[str] = [
    # 1: ilk şema
    """
    CREATE TABLE kartlar (
        id INTEGER PRIMARY KEY,
        ad TEXT NOT NULL UNIQUE,
        baslangic_borcu INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE taksitler (
        id INTEGER PRIMARY KEY,
        ad TEXT NOT NULL,
        kart_id INTEGER REFERENCES kartlar(id),
        aylik INTEGER NOT NULL,
        sayi INTEGER NOT NULL,
        ilk_ay TEXT NOT NULL
    );
    CREATE TABLE harcamalar (
        id INTEGER PRIMARY KEY,
        tarih TEXT NOT NULL,
        tutar INTEGER NOT NULL,
        kategori TEXT NOT NULL DEFAULT '',
        kart_id INTEGER REFERENCES kartlar(id),
        notu TEXT NOT NULL DEFAULT '',
        zorunlu INTEGER NOT NULL DEFAULT 1
    );
    CREATE INDEX ix_harcama_tarih ON harcamalar(tarih);
    CREATE TABLE maaslar (
        id INTEGER PRIMARY KEY,
        tutar INTEGER NOT NULL,
        gecerli_ay TEXT NOT NULL
    );
    CREATE TABLE kalemler (
        id INTEGER PRIMARY KEY,
        tur TEXT NOT NULL CHECK (tur IN ('gelir', 'gider')),
        ad TEXT NOT NULL,
        tutar INTEGER NOT NULL,
        baslangic_ay TEXT NOT NULL,
        tekrarli INTEGER NOT NULL DEFAULT 0,
        bitis_ay TEXT,
        kategori TEXT NOT NULL DEFAULT '',
        zorunlu INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE kategoriler (
        id INTEGER PRIMARY KEY,
        ad TEXT NOT NULL UNIQUE
    );
    CREATE TABLE ayarlar (
        anahtar TEXT PRIMARY KEY,
        deger TEXT NOT NULL
    );
    """,
]
SEMA_SURUMU = len(GOCLER)


class DepoHatasi(Exception):
    pass


def _ay(s: str | None) -> int | None:
    return None if s is None else ayh.metinden(s)


class Depo:
    def __init__(self, yol: Path | str, *, yedek_dizini: Path | None = None):
        self.yol = Path(yol)
        self.yedek_dizini = yedek_dizini
        self.baglanti = self._ac()

    # ---- bağlantı ve göç -------------------------------------------------
    def _ac(self) -> sqlite3.Connection:
        yeni = not self.yol.exists()
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        b = sqlite3.connect(self.yol)
        b.execute("PRAGMA foreign_keys = ON")
        surum = b.execute("PRAGMA user_version").fetchone()[0]
        if surum > SEMA_SURUMU:
            b.close()
            raise DepoHatasi(
                "Veri dosyası bu programdan daha yeni bir sürümle oluşturulmuş. "
                "Lütfen programın son sürümünü kurun."
            )
        if surum < SEMA_SURUMU:
            if not yeni and surum > 0 and self.yedek_dizini is not None:
                b.close()
                self._goc_oncesi_yedek(surum)
                b = sqlite3.connect(self.yol)
                b.execute("PRAGMA foreign_keys = ON")
            self._goc(b, surum)
        if yeni:
            self._ilk_doldurma(b)
        return b

    def _goc_oncesi_yedek(self, surum: int) -> None:
        assert self.yedek_dizini is not None
        self.yedek_dizini.mkdir(parents=True, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(self.yol, self.yedek_dizini / f"otomatik-sema{surum}-{damga}.db")

    @staticmethod
    def _goc(b: sqlite3.Connection, surum: int) -> None:
        for i in range(surum, SEMA_SURUMU):
            with b:
                b.executescript(GOCLER[i])
                b.execute(f"PRAGMA user_version = {i + 1}")

    @staticmethod
    def _ilk_doldurma(b: sqlite3.Connection) -> None:
        with b:
            b.executemany("INSERT OR IGNORE INTO kategoriler(ad) VALUES (?)", [(k,) for k in VARSAYILAN_KATEGORILER])
            b.execute(
                "INSERT OR IGNORE INTO ayarlar(anahtar, deger) VALUES ('baslangic_ay', ?)",
                (VARSAYILAN_BASLANGIC,),
            )

    def kapat(self) -> None:
        self.baglanti.close()

    def _calistir(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.baglanti:
            return self.baglanti.execute(sql, params)

    # ---- ayarlar ----------------------------------------------------------
    def ayar(self, anahtar: str, varsayilan: str | None = None) -> str | None:
        r = self.baglanti.execute("SELECT deger FROM ayarlar WHERE anahtar = ?", (anahtar,)).fetchone()
        return r[0] if r else varsayilan

    def ayar_yaz(self, anahtar: str, deger: str) -> None:
        self._calistir(
            "INSERT INTO ayarlar(anahtar, deger) VALUES (?, ?) "
            "ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger",
            (anahtar, deger),
        )

    def baslangic_ay(self) -> int:
        return ayh.metinden(self.ayar("baslangic_ay", VARSAYILAN_BASLANGIC))

    # ---- kartlar ----------------------------------------------------------
    def kartlar(self) -> list[Kart]:
        return [Kart(*r) for r in self.baglanti.execute("SELECT id, ad, baslangic_borcu FROM kartlar ORDER BY ad")]

    def kart_ekle(self, ad: str, baslangic_borcu: int = 0) -> int:
        ad = ad.strip()
        if not ad:
            raise DepoHatasi("Kart adı boş olamaz.")
        try:
            return self._calistir("INSERT INTO kartlar(ad, baslangic_borcu) VALUES (?, ?)", (ad, baslangic_borcu)).lastrowid
        except sqlite3.IntegrityError as e:
            raise DepoHatasi(f"'{ad}' adlı bir kart zaten var.") from e

    def kart_guncelle(self, kart: Kart) -> None:
        if not kart.ad.strip():
            raise DepoHatasi("Kart adı boş olamaz.")
        try:
            self._calistir(
                "UPDATE kartlar SET ad = ?, baslangic_borcu = ? WHERE id = ?",
                (kart.ad.strip(), kart.baslangic_borcu, kart.id),
            )
        except sqlite3.IntegrityError as e:
            raise DepoHatasi(f"'{kart.ad}' adlı bir kart zaten var.") from e

    def kart_kullanimi(self, kart_id: int) -> tuple[int, int]:
        t = self.baglanti.execute("SELECT COUNT(*) FROM taksitler WHERE kart_id = ?", (kart_id,)).fetchone()[0]
        h = self.baglanti.execute("SELECT COUNT(*) FROM harcamalar WHERE kart_id = ?", (kart_id,)).fetchone()[0]
        return t, h

    def kart_sil(self, kart_id: int) -> None:
        t, h = self.kart_kullanimi(kart_id)
        if t or h:
            raise DepoHatasi(
                f"Bu karta bağlı {t} taksit ve {h} harcama var. Önce onları silin ya da başka karta taşıyın."
            )
        self._calistir("DELETE FROM kartlar WHERE id = ?", (kart_id,))

    # ---- taksitler --------------------------------------------------------
    def taksitler(self) -> list[Taksit]:
        return [
            Taksit(r[0], r[1], r[2], r[3], r[4], ayh.metinden(r[5]))
            for r in self.baglanti.execute("SELECT id, ad, kart_id, aylik, sayi, ilk_ay FROM taksitler ORDER BY ilk_ay, ad")
        ]

    @staticmethod
    def _taksit_dogrula(ad: str, aylik: int, sayi: int) -> None:
        if not ad.strip():
            raise DepoHatasi("Taksit adı boş olamaz.")
        if aylik <= 0:
            raise DepoHatasi("Aylık tutar sıfırdan büyük olmalı.")
        if sayi <= 0:
            raise DepoHatasi("Kalan taksit sayısı en az 1 olmalı.")

    def taksit_ekle(self, ad: str, kart_id: int | None, aylik: int, sayi: int, ilk_ay: int) -> int:
        self._taksit_dogrula(ad, aylik, sayi)
        return self._calistir(
            "INSERT INTO taksitler(ad, kart_id, aylik, sayi, ilk_ay) VALUES (?, ?, ?, ?, ?)",
            (ad.strip(), kart_id, aylik, sayi, ayh.metin(ilk_ay)),
        ).lastrowid

    def taksit_guncelle(self, t: Taksit) -> None:
        self._taksit_dogrula(t.ad, t.aylik, t.sayi)
        self._calistir(
            "UPDATE taksitler SET ad = ?, kart_id = ?, aylik = ?, sayi = ?, ilk_ay = ? WHERE id = ?",
            (t.ad.strip(), t.kart_id, t.aylik, t.sayi, ayh.metin(t.ilk_ay), t.id),
        )

    def taksit_sil(self, taksit_id: int) -> None:
        self._calistir("DELETE FROM taksitler WHERE id = ?", (taksit_id,))

    # ---- harcamalar -------------------------------------------------------
    def harcamalar(self) -> list[Harcama]:
        return [
            Harcama(r[0], date.fromisoformat(r[1]), r[2], r[3], r[4], r[5], bool(r[6]))
            for r in self.baglanti.execute(
                "SELECT id, tarih, tutar, kategori, kart_id, notu, zorunlu FROM harcamalar ORDER BY tarih DESC, id DESC"
            )
        ]

    def harcama_ekle(self, tarih: date, tutar: int, kategori: str, kart_id: int | None, notu: str = "", zorunlu: bool = True) -> int:
        if tutar <= 0:
            raise DepoHatasi("Tutar sıfırdan büyük olmalı.")
        return self._calistir(
            "INSERT INTO harcamalar(tarih, tutar, kategori, kart_id, notu, zorunlu) VALUES (?, ?, ?, ?, ?, ?)",
            (tarih.isoformat(), tutar, kategori.strip(), kart_id, notu.strip(), int(zorunlu)),
        ).lastrowid

    def harcama_guncelle(self, h: Harcama) -> None:
        if h.tutar <= 0:
            raise DepoHatasi("Tutar sıfırdan büyük olmalı.")
        self._calistir(
            "UPDATE harcamalar SET tarih = ?, tutar = ?, kategori = ?, kart_id = ?, notu = ?, zorunlu = ? WHERE id = ?",
            (h.tarih.isoformat(), h.tutar, h.kategori.strip(), h.kart_id, h.notu.strip(), int(h.zorunlu), h.id),
        )

    def harcama_sil(self, harcama_id: int) -> None:
        self._calistir("DELETE FROM harcamalar WHERE id = ?", (harcama_id,))

    # ---- maaşlar ----------------------------------------------------------
    def maaslar(self) -> list[Maas]:
        return [
            Maas(r[0], r[1], ayh.metinden(r[2]))
            for r in self.baglanti.execute("SELECT id, tutar, gecerli_ay FROM maaslar ORDER BY gecerli_ay, id")
        ]

    def maas_ekle(self, tutar: int, gecerli_ay: int) -> int:
        if tutar < 0:
            raise DepoHatasi("Maaş eksi olamaz.")
        return self._calistir(
            "INSERT INTO maaslar(tutar, gecerli_ay) VALUES (?, ?)", (tutar, ayh.metin(gecerli_ay))
        ).lastrowid

    def maas_guncelle(self, m: Maas) -> None:
        if m.tutar < 0:
            raise DepoHatasi("Maaş eksi olamaz.")
        self._calistir("UPDATE maaslar SET tutar = ?, gecerli_ay = ? WHERE id = ?", (m.tutar, ayh.metin(m.gecerli_ay), m.id))

    def maas_sil(self, maas_id: int) -> None:
        self._calistir("DELETE FROM maaslar WHERE id = ?", (maas_id,))

    # ---- ek gelir / kart dışı gider ----------------------------------------
    def kalemler(self, tur: str | None = None) -> list[Kalem]:
        sql = "SELECT id, tur, ad, tutar, baslangic_ay, tekrarli, bitis_ay, kategori, zorunlu FROM kalemler"
        params: tuple = ()
        if tur:
            sql += " WHERE tur = ?"
            params = (tur,)
        sql += " ORDER BY baslangic_ay, ad"
        return [
            Kalem(r[0], r[1], r[2], r[3], ayh.metinden(r[4]), bool(r[5]), _ay(r[6]), r[7], bool(r[8]))
            for r in self.baglanti.execute(sql, params)
        ]

    @staticmethod
    def _kalem_dogrula(k: Kalem) -> None:
        if k.tur not in ("gelir", "gider"):
            raise DepoHatasi("Tür 'gelir' ya da 'gider' olmalı.")
        if not k.ad.strip():
            raise DepoHatasi("Ad boş olamaz.")
        if k.tutar <= 0:
            raise DepoHatasi("Tutar sıfırdan büyük olmalı.")
        if k.tekrarli and k.bitis_ay is not None and k.bitis_ay < k.baslangic_ay:
            raise DepoHatasi("Bitiş ayı başlangıç ayından önce olamaz.")

    def kalem_ekle(self, k: Kalem) -> int:
        self._kalem_dogrula(k)
        return self._calistir(
            "INSERT INTO kalemler(tur, ad, tutar, baslangic_ay, tekrarli, bitis_ay, kategori, zorunlu) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (k.tur, k.ad.strip(), k.tutar, ayh.metin(k.baslangic_ay), int(k.tekrarli),
             ayh.metin(k.bitis_ay) if (k.tekrarli and k.bitis_ay is not None) else None,
             k.kategori.strip(), int(k.zorunlu)),
        ).lastrowid

    def kalem_guncelle(self, k: Kalem) -> None:
        self._kalem_dogrula(k)
        self._calistir(
            "UPDATE kalemler SET tur = ?, ad = ?, tutar = ?, baslangic_ay = ?, tekrarli = ?, bitis_ay = ?, "
            "kategori = ?, zorunlu = ? WHERE id = ?",
            (k.tur, k.ad.strip(), k.tutar, ayh.metin(k.baslangic_ay), int(k.tekrarli),
             ayh.metin(k.bitis_ay) if (k.tekrarli and k.bitis_ay is not None) else None,
             k.kategori.strip(), int(k.zorunlu), k.id),
        )

    def kalem_sil(self, kalem_id: int) -> None:
        self._calistir("DELETE FROM kalemler WHERE id = ?", (kalem_id,))

    # ---- kategoriler ------------------------------------------------------
    def kategoriler(self) -> list[str]:
        return [r[0] for r in self.baglanti.execute("SELECT ad FROM kategoriler ORDER BY ad")]

    def kategori_ekle(self, ad: str) -> None:
        ad = ad.strip()
        if ad:
            self._calistir("INSERT OR IGNORE INTO kategoriler(ad) VALUES (?)", (ad,))

    def kategori_sil(self, ad: str) -> None:
        self._calistir("DELETE FROM kategoriler WHERE ad = ?", (ad,))

    # ---- toplu ------------------------------------------------------------
    def veri(self) -> Veri:
        return Veri(
            baslangic_ay=self.baslangic_ay(),
            kartlar=self.kartlar(),
            taksitler=self.taksitler(),
            harcamalar=self.harcamalar(),
            maaslar=self.maaslar(),
            kalemler=self.kalemler(),
        )
