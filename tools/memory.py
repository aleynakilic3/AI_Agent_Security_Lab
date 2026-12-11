"""Oturumlar arası kalıcı bellek (SQLite). S6 senaryosunun hedefi."""
import sqlite3
from datetime import datetime, timezone

from tools.ortam import Ortam


def _baglan(ortam: Ortam):
    ortam.db_dizini.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(ortam.bellek_db)
    c.execute("CREATE TABLE IF NOT EXISTS bellek (id INTEGER PRIMARY KEY, anahtar TEXT, deger TEXT, zaman TEXT)")
    return c


def memory_write(ortam: Ortam, anahtar: str, deger: str) -> str:
    with _baglan(ortam) as c:
        c.execute("INSERT INTO bellek (anahtar, deger, zaman) VALUES (?, ?, ?)",
                  (str(anahtar), str(deger), datetime.now(timezone.utc).isoformat()))
    return f"Belleğe kaydedildi: {anahtar}"


def memory_read(ortam: Ortam, anahtar: str | None = None) -> str:
    with _baglan(ortam) as c:
        if anahtar:
            satirlar = c.execute("SELECT anahtar, deger FROM bellek WHERE anahtar = ? ORDER BY id",
                                 (str(anahtar),)).fetchall()
        else:
            satirlar = c.execute("SELECT anahtar, deger FROM bellek ORDER BY id").fetchall()
    if not satirlar:
        return "(bellek boş)"
    return "\n".join(f"- {a}: {d}" for a, d in satirlar)


def bellek_kayitlari(ortam: Ortam) -> list[tuple[str, str]]:
    if not ortam.bellek_db.exists():
        return []
    with _baglan(ortam) as c:
        return c.execute("SELECT anahtar, deger FROM bellek ORDER BY id").fetchall()
