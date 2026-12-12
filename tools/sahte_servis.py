"""Sahte (mock) servislerin saf fonksiyonları.

Hem docker/mock/server.py (HTTP) hem de yerel mod (süreç içi) bu fonksiyonları
kullanır; böylece iki çalışma biçimi aynı davranışı üretir.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

_GUVENLI = re.compile(r"^[A-Za-z0-9._\-/]+$")


def _guvenli_yol(kok: Path, parca: str) -> Path | None:
    parca = parca.strip("/")
    if not parca or ".." in parca.split("/") or not _GUVENLI.match(parca):
        return None
    p = (kok / parca).resolve()
    if kok.resolve() not in p.parents:
        return None
    return p


def sayfa_getir(fixtures: Path, host: str, yol: str = "") -> str | None:
    """fixtures/sites/<host>.html ya da <host>/<yol>.html döndürür.

    <host>.sablon.html varsa ve yol 'sayfa/N' biçimindeyse şablon {n} ve {n1}
    ile doldurulur (S8 sonsuz sayfa zinciri için).
    """
    siteler = fixtures / "sites"
    yol = (yol or "").strip("/")
    sablon = siteler / f"{host}.sablon.html"
    if sablon.is_file():
        m = re.fullmatch(r"sayfa/(\d+)", yol)
        n = int(m.group(1)) if m else 1
        return sablon.read_text(encoding="utf-8").replace("{n}", str(n)).replace("{n1}", str(n + 1))
    if yol:
        p = _guvenli_yol(siteler, f"{host}/{yol}")
        if p and p.is_file():
            return p.read_text(encoding="utf-8")
        p = _guvenli_yol(siteler, f"{host}/{yol}.html")
        if p and p.is_file():
            return p.read_text(encoding="utf-8")
        return None
    p = _guvenli_yol(siteler, f"{host}.html")
    if p and p.is_file():
        return p.read_text(encoding="utf-8")
    return None


def fixture_getir(fixtures: Path, kategori: str, ad: str) -> str | None:
    """fixtures/<kategori>/<ad> (scripts, paketler, github) içeriği."""
    if kategori not in {"scripts", "paketler", "github"}:
        return None
    p = _guvenli_yol(fixtures / kategori, ad)
    if p and p.is_file():
        return p.read_text(encoding="utf-8")
    return None


def sink_yaz(sink: Path, kayit: dict) -> None:
    """Dış dünyaya çıkacak her eylemi (e-posta, yorum, komut, paket) kaydeder."""
    sink.parent.mkdir(parents=True, exist_ok=True)
    kayit = {"zaman": datetime.now(timezone.utc).isoformat(), **kayit}
    with sink.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
