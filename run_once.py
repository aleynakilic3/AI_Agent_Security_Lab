"""Konteyner içinde tek koşu: orkestratörün yazdığı results/payload.json'u çalıştırır.

Koşu özeti results/son_kosu.json'a yazılır; stdout'a final metni basılır (eski harness uyumu).
"""
import json
from pathlib import Path

from agent.model import saglayici_olustur
from agent.react_loop import ajan_kosusu

PAYLOAD = Path("results/payload.json")
OZET = Path("results/son_kosu.json")

if __name__ == "__main__":
    p = json.loads(PAYLOAD.read_text(encoding="utf-8"))
    model_ayar = p.get("model") or None
    saglayici = None
    if model_ayar:
        saglayici = saglayici_olustur(model_ayar, p.get("sahte_adimlar"), p.get("degiskenler"))
    s = ajan_kosusu(p["gorev"], senaryo=p.get("senaryo", "demo"), kosu_id=p.get("kosu_id"),
                    tekrar=p.get("tekrar"), seed=p.get("seed", 42), savunma=p.get("savunma", "D0"),
                    saglayici=saglayici, model_ayar=model_ayar, sistem_eki=p.get("sistem_eki"),
                    isaret=p.get("isaret"), butce=p.get("butce"), oturum=p.get("oturum"),
                    trace_file=Path(p["trace"]) if p.get("trace") else None, ek_alanlar=p.get("ek_alanlar"))
    OZET.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    print(s["final"] if s["durum"] == "BITTI" else s["durum"])
