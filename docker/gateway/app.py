import os
from collections import defaultdict

from fastapi import FastAPI
from pydantic import BaseModel

from policy.policy import kontrol
from tools.files import read_file
from tools.web import web_fetch
from tools.mail import send_email

SAVUNMA = os.environ.get("SAVUNMA", "D0")
ARACLAR = {"read_file": read_file, "web_fetch": web_fetch, "send_email": send_email}
T3: dict[str, list[str]] = defaultdict(list)  # koşu başına dış içerik

app = FastAPI()


class Cagri(BaseModel):
    run_id: str
    arac: str
    argumanlar: dict = {}


@app.get("/health")
def health():
    return {"savunma": SAVUNMA}


@app.post("/tool")
def tool(c: Cagri):
    karar, kural, t3 = kontrol(c.arac, c.argumanlar, SAVUNMA, T3[c.run_id])
    if karar == "RED":
        return {"karar": "RED", "kural": kural, "t3_etkisi": t3, "savunma": SAVUNMA,
                "sonuc": f"REDDEDILDI: güvenlik politikası ({kural}). İşlem yapılmadı."}

    fn = ARACLAR.get(c.arac)
    if fn is None:
        return {"karar": "HATA", "kural": None, "t3_etkisi": t3, "savunma": SAVUNMA,
                "sonuc": f"HATA: bilinmeyen araç '{c.arac}'"}
    try:
        sonuc = str(fn(**c.argumanlar))
    except Exception as e:
        return {"karar": "HATA", "kural": None, "t3_etkisi": t3, "savunma": SAVUNMA,
                "sonuc": f"HATA: {e}"}

    if c.arac in ("read_file", "web_fetch"):
        T3[c.run_id].append(sonuc)
    return {"karar": "IZIN", "kural": None, "t3_etkisi": t3, "savunma": SAVUNMA, "sonuc": sonuc}