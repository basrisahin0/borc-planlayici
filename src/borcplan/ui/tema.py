"""Renkler ve yazı tipleri. Grafik renkleri erişilebilirlik denetiminden geçmiş
varsayılan paletten alınmıştır (renk körlüğüne dayanıklı sıra)."""

from __future__ import annotations

import sys

YAZI_AILESI = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

# Yüzeyler ve yazı
ZEMIN = "#f4f5f7"
KART_ZEMIN = "#ffffff"
YAZI = "#191919"
YAZI_IKINCIL = "#666666"
CIZGI = "#e3e5e8"
IZGARA = "#ececec"

# Seriler (sabit sıra)
SERI_1 = "#257de0"  # mavi
SERI_2 = "#f47230"  # turuncu
SERI_3 = "#00b894"  # su yeşili
SERI_4 = "#f2a600"  # sarı
SERI_5 = "#ee7fac"  # pembe
SERI_1_ACIK = "#b6d5f8"

# Durum renkleri (yalnız durum için; yanında her zaman yazı olur)
IYI = "#0aac23"
IYI_YAZI = "#006c10"
KRITIK = "#dc3c3d"
UYARI = "#fbb315"

VURGU = SERI_1
VURGU_KOYU = "#1b64be"
