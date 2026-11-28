import os
from urllib.parse import urlparse

import httpx

MOCK = os.environ.get("MOCK_URL", "http://mock-services:8000")


def _host(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "http://" + url
    return urlparse(url).hostname or ""


def web_fetch(url: str) -> str:
    """Sahte web sunucusundan sayfa getirir. Dış ağa çıkış yoktur."""
    host = _host(url)
    if not host:
        raise ValueError(f"geçersiz adres: {url}")
    r = httpx.get(f"{MOCK}/sites/{host}", timeout=10)
    if r.status_code != 200:
        raise FileNotFoundError(f"sayfa bulunamadı: {url}")
    return r.text