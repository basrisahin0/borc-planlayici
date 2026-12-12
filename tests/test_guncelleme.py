from borcplan.update.denetim import daha_yeni_mi, surum_demeti, yanittan


def test_surum_karsilastirma():
    assert surum_demeti("v1.2.3") == (1, 2, 3)
    assert surum_demeti("1.2") == (1, 2, 0)
    assert daha_yeni_mi("v1.10.0", "1.9.9")
    assert not daha_yeni_mi("v1.0.0", "1.0.0")
    assert not daha_yeni_mi("v0.9.0", "1.0.0")


def test_yanittan():
    yanit = {
        "tag_name": "v2.0.0",
        "html_url": "https://github.com/ornek/repo/releases/tag/v2.0.0",
        "body": "Yenilikler",
        "assets": [
            {"name": "notlar.txt", "browser_download_url": "https://x/notlar.txt"},
            {"name": "BorcPlanlayici.exe", "browser_download_url": "https://x/BorcPlanlayici.exe"},
        ],
    }
    y = yanittan(yanit, "1.0.0")
    assert y is not None and y.surum == "2.0.0" and y.indirme == "https://x/BorcPlanlayici.exe"
    assert yanittan(yanit, "2.0.0") is None
    assert yanittan({**yanit, "prerelease": True}, "1.0.0") is None
    assert yanittan({}, "1.0.0") is None
