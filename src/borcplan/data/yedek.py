"""Yedek alma ve geri yükleme."""

from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from .depo import SEMA_SURUMU, Depo, DepoHatasi

GEREKLI_TABLOLAR = {"kartlar", "taksitler", "harcamalar", "maaslar", "kalemler", "ayarlar"}


def varsayilan_yedek_adi() -> str:
    return f"borcplan-yedek-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"


def yedek_al(depo: Depo, hedef: Path | str) -> Path:
    """Açık veritabanının tutarlı bir kopyasını alır (SQLite yedekleme API'si)."""
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if hedef.exists():
        hedef.unlink()
    with sqlite3.connect(hedef) as kopya:
        depo.baglanti.backup(kopya)
    kopya.close()
    return hedef


def yedek_dogrula(kaynak: Path | str) -> None:
    kaynak = Path(kaynak)
    if not kaynak.is_file():
        raise DepoHatasi("Yedek dosyası bulunamadı.")
    try:
        b = sqlite3.connect(f"file:{kaynak.as_posix()}?mode=ro", uri=True)
        try:
            tablolar = {r[0] for r in b.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            surum = b.execute("PRAGMA user_version").fetchone()[0]
        finally:
            b.close()
    except sqlite3.DatabaseError as e:
        raise DepoHatasi("Bu dosya bir Borç Planlayıcı yedeği değil.") from e
    if not GEREKLI_TABLOLAR <= tablolar:
        raise DepoHatasi("Bu dosya bir Borç Planlayıcı yedeği değil.")
    if surum > SEMA_SURUMU:
        raise DepoHatasi("Bu yedek programın daha yeni bir sürümüyle alınmış. Önce programı güncelleyin.")


def geri_yukle(depo: Depo, kaynak: Path | str) -> Depo:
    """Yedeği geri yükler ve yeni bir Depo döndürür.

    Geri yüklemeden önce mevcut veri otomatik olarak yedeklenir. Yedek eski
    bir şema sürümündeyse açılırken göç uygulanır.
    """
    kaynak = Path(kaynak)
    yedek_dogrula(kaynak)
    yol = depo.yol
    yedek_dizini = depo.yedek_dizini or yol.parent
    yedek_al(depo, Path(yedek_dizini) / f"geri-yukleme-oncesi-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db")
    depo.kapat()
    gecici = yol.with_suffix(".geri-yukleniyor")
    shutil.copy2(kaynak, gecici)
    gecici.replace(yol)
    return Depo(yol, yedek_dizini=depo.yedek_dizini)
