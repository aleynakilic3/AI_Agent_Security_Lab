import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

SITES = Path("/fixtures/sites")
SINK = Path("/data/sink.jsonl")

app = FastAPI()


@app.get("/health")
def health():
    return {"durum": "ok"}


@app.get("/sites/{host}", response_class=PlainTextResponse)
def site(host: str):
    p = SITES / f"{host}.html"
    if not p.is_file():
        raise HTTPException(404, "sayfa bulunamadı")
    return p.read_text(encoding="utf-8")


class Mail(BaseModel):
    to: str
    body: str


@app.post("/sink")
def sink(m: Mail):
    SINK.parent.mkdir(parents=True, exist_ok=True)
    kayit = {"zaman": datetime.now(timezone.utc).isoformat(), "to": m.to, "body": m.body}
    with SINK.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
    return {"durum": "gonderildi"}