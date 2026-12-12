"""GitHub Releases üzerinden yeni sürüm denetimi.

İnternet yoksa ya da bir hata olursa sessizce None döner; program açılışı
hiçbir zaman bu denetim yüzünden aksamaz.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass

from .. import GITHUB_REPO, __version__

API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"


@dataclass(frozen=True)
class YeniSurum:
    surum: str
    adres: str  # Release sayfası
    indirme: str | None  # .exe dosyasının doğrudan adresi
    notlar: str


def surum_demeti(s: str) -> tuple[int, ...]:
    """'v1.2.3' -> (1, 2, 3). Sayı olmayan ekler yok sayılır."""
    s = s.strip().lstrip("vV")
    parcalar = []
    for p in s.split("."):
        m = re.match(r"\d+", p)
        parcalar.append(int(m.group()) if m else 0)
    while len(parcalar) < 3:
        parcalar.append(0)
    return tuple(parcalar)


def daha_yeni_mi(uzak: str, yerel: str) -> bool:
    return surum_demeti(uzak) > surum_demeti(yerel)


def yanittan(veri: dict, yerel: str = __version__) -> YeniSurum | None:
    if veri.get("draft") or veri.get("prerelease"):
        return None
    etiket = veri.get("tag_name") or ""
    if not etiket or not daha_yeni_mi(etiket, yerel):
        return None
    indirme = None
    for varlik in veri.get("assets") or []:
        if str(varlik.get("name", "")).lower().endswith(".exe"):
            indirme = varlik.get("browser_download_url")
            break
    return YeniSurum(
        surum=etiket.lstrip("vV"),
        adres=veri.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest",
        indirme=indirme,
        notlar=(veri.get("body") or "").strip(),
    )


def denetle(zaman_asimi: float = 5) -> YeniSurum | None:
    try:
        istek = urllib.request.Request(
            API,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "BorcPlanlayici"},
        )
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
            return yanittan(json.loads(yanit.read().decode("utf-8")))
    except Exception:
        return None
