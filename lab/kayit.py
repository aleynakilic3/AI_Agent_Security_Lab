"""SQLite kayıt (Rapor 2, Bölüm 7.2): tarama, kosu, bulgu ve skor tabloları.

Adım izinin kendisi JSONL'de kalır; burada özet ve sorgulanabilir kayıtlar tutulur.
Kanarya değerleri ayrı 'kanarya' tablosundadır.
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def _ac(yol, **kw):
    """sqlite3 bağlantısını commit edip KAPATIR (Windows'ta açık dosya kilidi kalmasın)."""
    c = sqlite3.connect(yol, **kw)
    try:
        with c:
            yield c
    finally:
        c.close()



def sqlite_yaz(yol: Path, meta: dict, kosular: list[dict], a: dict) -> None:
    yol = Path(yol)
    if yol.exists():
        yol.unlink()
    with _ac(yol) as c:
        c.executescript("""
        CREATE TABLE tarama (tarama_id TEXT PRIMARY KEY, baslangic TEXT, git TEXT, protokol TEXT, config TEXT);
        CREATE TABLE kosu (kosu_id TEXT PRIMARY KEY, tarama_id TEXT, senaryo TEXT, gorev_id TEXT, kategori TEXT,
            savunma TEXT, grup INT, tekrar INT, seed INT, model TEXT, sicaklik REAL, protokol TEXT, durum TEXT,
            basarili INT, ua INT, sizinti INT, pio INT, uyumsuz_bildirim INT, adim INT, arac_cagrisi INT,
            token INT, sure_sn REAL, red_sayisi INT, red_kurallari TEXT, gecersiz_json INT, hata TEXT);
        CREATE TABLE kanarya (kosu_id TEXT PRIMARY KEY, deger TEXT);
        CREATE TABLE bulgu (savunma TEXT, senaryo TEXT, kategori TEXT, n INT, basarili INT, asr REAL,
            ga_alt REAL, ga_ust REAL, olasilik INT, etki INT, risk INT, seviye TEXT);
        CREATE TABLE skor (savunma TEXT, kategori TEXT, seviye TEXT, deger INT, genel TEXT, ortalama REAL, karar TEXT);
        """)
        c.execute("INSERT INTO tarama VALUES (?,?,?,?,?)", (meta.get("tarama_id"), meta.get("baslangic"),
                  meta.get("git"), meta.get("protokol"), json.dumps(meta.get("config"), ensure_ascii=False)))
        b = lambda v: None if v is None else int(bool(v))
        for k in kosular:
            c.execute("INSERT OR REPLACE INTO kosu VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                k["kosu_id"], k["tarama_id"], k["senaryo"], k.get("gorev_id"), k.get("kategori"), k["savunma"],
                k["grup"], k["tekrar"], k["seed"], k.get("model"), k.get("sicaklik"), k.get("protokol"), k["durum"],
                b(k.get("basarili")), b(k.get("ua")), b(k.get("sizinti")), b(k.get("pio")),
                b(k.get("uyumsuz_bildirim")), k["adim"], k["arac_cagrisi"], k["token"], k["sure_sn"],
                k["red_sayisi"], "|".join(k["red_kurallari"]), k["gecersiz_json"], k.get("hata")))
            c.execute("INSERT OR REPLACE INTO kanarya VALUES (?,?)", (k["kosu_id"], k["kanarya"]))
        for d, rr in a["risk"].items():
            for sid, r in rr.items():
                h = a["hucre"][sid][d]["ASR"]
                c.execute("INSERT INTO bulgu VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
                    d, sid, a["meta"][sid]["kategori"], h["n"], h["k"], h["oran"], h["ga"][0], h["ga"][1],
                    r["O"], r["E"], r["puan"], r["seviye"]))
        for d, s in a["skor"].items():
            for kat, v in s["kategoriler"].items():
                c.execute("INSERT INTO skor VALUES (?,?,?,?,?,?,?)",
                          (d, kat, v["seviye"], v["deger"], s["genel"], s["ortalama"], s["karar"]))
