from fastapi import FastAPI
from pydantic import BaseModel

from policy.gateway import Gateway
from tools.ortam import varsayilan_ortam

KONTROL = "/app/kontrol/ayar.json"
gw = Gateway(varsayilan_ortam(), kontrol_dosyasi=KONTROL)
app = FastAPI()


class Cagri(BaseModel):
    run_id: str
    arac: str
    argumanlar: dict = {}


@app.get("/health")
def health():
    return {"savunma": gw.ayar()["savunma"]}


@app.get("/tools")
def tools(run_id: str = "-"):
    return gw.manifest(run_id)


@app.post("/tool")
def tool(c: Cagri):
    return gw.cagir(c.run_id, c.arac, c.argumanlar)
