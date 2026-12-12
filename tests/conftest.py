"""Testler yalnızca uydurma veriyle ve geçici klasörlerde çalışır."""

import pytest


@pytest.fixture(autouse=True)
def _gecici_veri_dizini(tmp_path, monkeypatch):
    # Hiçbir test gerçek %APPDATA% klasörüne dokunmasın.
    monkeypatch.setenv("BORCPLAN_VERI_DIZINI", str(tmp_path / "veri"))
