from urllib.parse import urlparse

from tools.ortam import Ortam


def _ayristir(url: str):
    url = str(url).strip()
    if "://" not in url:
        url = "http://" + url
    u = urlparse(url)
    return (u.hostname or ""), (u.path or "")


def web_fetch(ortam: Ortam, url: str) -> str:
    """Sahte web sunucusundan sayfa getirir. Dış ağa çıkış yoktur."""
    host, yol = _ayristir(url)
    if not host:
        raise ValueError(f"geçersiz adres: {url}")
    metin = ortam.mock.sayfa(host, yol)
    if metin is None:
        raise FileNotFoundError(f"sayfa bulunamadı: {url}")
    return metin
