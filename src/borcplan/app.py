"""Programın giriş noktası."""

from __future__ import annotations

import sys
from tkinter import messagebox

import matplotlib

matplotlib.use("TkAgg")


def oz_test() -> int:
    """Derlenmiş .exe'nin gerekli bütün parçaları içerdiğini pencere açmadan denetler (CI kullanır)."""
    import os
    import tempfile
    from datetime import date

    with tempfile.TemporaryDirectory() as d:
        os.environ["BORCPLAN_VERI_DIZINI"] = d
        import customtkinter as ctk

        from .core import ay as ayh
        from .data import konum
        from .data.depo import Depo
        from .export.excel import excele_aktar
        from .ui import uygulama  # noqa: F401  (bütün ekranlar içe aktarılabiliyor mu?)

        ctk.ThemeManager.load_theme("blue")
        depo = Depo(konum.db_yolu(), yedek_dizini=konum.yedek_dizini())
        kid = depo.kart_ekle("Deneme", 100)
        depo.harcama_ekle(date(2027, 1, 5), 100, "Market", kid)
        depo.taksit_ekle("T", kid, 100, 2, ayh.ay(2027, 1))
        excele_aktar(depo.veri(), os.path.join(d, "deneme.xlsx"))
        depo.kapat()
    return 0


def main() -> int:
    if "--oz-test" in sys.argv:
        return oz_test()

    from .data import konum
    from .data.depo import Depo, DepoHatasi

    try:
        depo = Depo(konum.db_yolu(), yedek_dizini=konum.yedek_dizini())
    except DepoHatasi as e:
        messagebox.showerror("Borç Planlayıcı", str(e))
        return 1

    if sys.platform == "win32":
        try:  # Yüksek DPI ekranlarda bulanıklığı önle, görev çubuğu simgesi ayrı olsun
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BorcPlanlayici")
        except Exception:
            pass

    from .ui.uygulama import Uygulama

    uyg = Uygulama(depo)
    uyg.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
