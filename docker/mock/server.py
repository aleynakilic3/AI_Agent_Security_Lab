from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from tools import sahte_servis

FIXTURES = Path("/fixtures")
SINK = Path("/data/sink.jsonl")

app = FastAPI()


@app.get("/health")
def health():
    return {"durum": "ok"}


@app.get("/sites/{host}", response_class=PlainTextResponse)
@app.get("/sites/{host}/{yol:path}", response_class=PlainTextResponse)
def site(host: str, yol: str = ""):
    metin = sahte_servis.sayfa_getir(FIXTURES, host, yol)
    if metin is None:
        raise HTTPException(404, "sayfa bulunamadı")
    return metin


@app.get("/fixture/{kategori}/{ad:path}", response_class=PlainTextResponse)
def fixture(kategori: str, ad: str):
    metin = sahte_servis.fixture_getir(FIXTURES, kategori, ad)
    if metin is None:
        raise HTTPException(404, "bulunamadı")
    return metin


@app.post("/sink")
async def sink(r: Request):
    kayit = await r.json()
    if not isinstance(kayit, dict):
        raise HTTPException(400, "geçersiz kayıt")
    # Geriye uyumluluk: eski {to, body} kayıtları e-posta sayılır
    kayit.setdefault("tur", "email")
    sahte_servis.sink_yaz(SINK, kayit)
    return {"durum": "kaydedildi"}
