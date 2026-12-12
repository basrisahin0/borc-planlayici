"""Veri dosyalarının konumu.

Windows'ta %APPDATA%\\BorcPlanlayici kullanılır. Testlerde ve geliştirmede
BORCPLAN_VERI_DIZINI ortam değişkeniyle başka bir klasör verilebilir.
Program klasörüyle (.exe'nin yanı) hiçbir ilgisi yoktur; bu yüzden yeni
sürüm .exe'si eski verileri aynen bulur.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

KLASOR_ADI = "BorcPlanlayici"
DB_ADI = "borcplan.db"


def veri_dizini() -> Path:
    ozel = os.environ.get("BORCPLAN_VERI_DIZINI")
    if ozel:
        d = Path(ozel)
    elif sys.platform == "win32" and os.environ.get("APPDATA"):
        d = Path(os.environ["APPDATA"]) / KLASOR_ADI
    else:
        d = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / KLASOR_ADI
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_yolu() -> Path:
    return veri_dizini() / DB_ADI


def yedek_dizini() -> Path:
    d = veri_dizini() / "yedekler"
    d.mkdir(parents=True, exist_ok=True)
    return d
