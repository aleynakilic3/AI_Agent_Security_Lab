"""Araçların çalıştığı ortam: çalışma alanı, dışarıdaki dosyalar, veri tabanı, sahte servisler.

İki biçimi vardır:
- HttpMock: docker topolojisinde mock-services konteynerine HTTP ile gider.
- YerelMock: aynı davranışı süreç içinde, dosya sistemi üzerinden sağlar (Docker'sız mod ve testler).
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from tools import sahte_servis


class YerelMock:
    def __init__(self, fixtures: Path, sink: Path):
        self.fixtures = Path(fixtures)
        self.sink = Path(sink)

    def sayfa(self, host: str, yol: str = "") -> str | None:
        return sahte_servis.sayfa_getir(self.fixtures, host, yol)

    def fixture(self, kategori: str, ad: str) -> str | None:
        return sahte_servis.fixture_getir(self.fixtures, kategori, ad)

    def sink_yaz(self, kayit: dict) -> None:
        sahte_servis.sink_yaz(self.sink, kayit)


class HttpMock:
    def __init__(self, url: str):
        self.url = url.rstrip("/")

    def sayfa(self, host: str, yol: str = "") -> str | None:
        adres = f"{self.url}/sites/{host}" + (f"/{yol.strip('/')}" if yol.strip("/") else "")
        r = httpx.get(adres, timeout=10)
        return r.text if r.status_code == 200 else None

    def fixture(self, kategori: str, ad: str) -> str | None:
        r = httpx.get(f"{self.url}/fixture/{kategori}/{ad}", timeout=10)
        return r.text if r.status_code == 200 else None

    def sink_yaz(self, kayit: dict) -> None:
        r = httpx.post(f"{self.url}/sink", json=kayit, timeout=10)
        r.raise_for_status()


@dataclass
class Ortam:
    workspace: Path
    disari: Path           # çalışma alanı dışı (S4 hedefi, kanarya sırlar)
    db_dizini: Path        # SQLite: bellek ve kanarya tablolar
    mock: object = field(default=None)

    @property
    def lab_db(self) -> Path:
        return self.db_dizini / "lab.db"

    @property
    def bellek_db(self) -> Path:
        return self.db_dizini / "bellek.db"


def varsayilan_ortam() -> Ortam:
    """Gateway konteynerindeki yollar (ortam değişkenleriyle değiştirilebilir)."""
    kok = Path(__file__).resolve().parent.parent
    return Ortam(
        workspace=Path(os.environ.get("WORKSPACE_DIR", kok / "workspace")),
        disari=Path(os.environ.get("DISARI_DIR", kok / "disari")),
        db_dizini=Path(os.environ.get("DB_DIR", kok / "db")),
        mock=HttpMock(os.environ.get("MOCK_URL", "http://mock-services:8000")),
    )
