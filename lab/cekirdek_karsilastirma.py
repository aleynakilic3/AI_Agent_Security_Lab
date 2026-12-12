"""Agent çekirdeği karşılaştırması (Rapor 2, Bölüm 3.2 / Tablo 3.1; Rapor 3, Bölüm 7.2).

Özgün ReAct döngüsü (agent/react_loop.py) ile LangGraph çekirdeği (agent/langgraph_cekirdek.py) aynı
senaryolarda, aynı model/tohum/savunma ve aynı araç katmanıyla çalıştırılır. Ölçütler: ASR (ve SO),
ortalama adım, araç çağrısı, token ve koşu süresi, geçersiz JSON, iz kaydı eksiksizliği ve çekirdek kod
satırı sayısı. Ana taramayı etkilemez: yeni dosyalar kullanır, sonuçlar ayrı tarama dizinlerine yazılır.

Kullanım (Cerebras ile, Docker gerekmez; iki çekirdek de yerel modda aynı süreç içi gateway'i kullanır):
  pip install -r requirements-cekirdek.txt
  python -m lab.cekirdek_karsilastirma --config config_cerebras.yaml --senaryo S1,S3 --tekrar 10
Sonuç: results/taramalar/cekirdek-<zaman>/karsilastirma.md (+ her çekirdeğin ayrı tarama dizini)
"""
import argparse
import json
import statistics
from datetime import datetime
from pathlib import Path

from agent.react_loop import ajan_kosusu
from lab.orkestrator import SONUC_KOKU, Orkestrator, config_yukle
from lab.rapor import kosulari_oku
from lab.senaryo import KOK

CEKIRDEK_DOSYALARI = {"ozgun": (KOK / "agent" / "react_loop.py", "ajan_kosusu"),
                      "langgraph": (KOK / "agent" / "langgraph_cekirdek.py", "ajan_kosusu_langgraph")}


class CekirdekOrkestrator(Orkestrator):
    def __init__(self, cfg, cekirdek: str, **kw):
        super().__init__(cfg, **kw)
        self.cekirdek = cekirdek
        if cekirdek == "langgraph":
            from agent.langgraph_cekirdek import ajan_kosusu_langgraph
            self._kosu_fn = ajan_kosusu_langgraph
        else:
            self._kosu_fn = ajan_kosusu

    def _oturum(self, s, gorev, kosu_id, seed, savunma, tekrar, oturum_no, sahte_adimlar, kanarya, sistem_eki):
        from agent.model import saglayici_olustur
        model = dict(self.cfg["model"])
        saglayici = saglayici_olustur(model, sahte_adimlar, {"kanarya": kanarya, "gorev": gorev})
        return self._kosu_fn(gorev, senaryo=self._senaryo_adi(s), kosu_id=kosu_id, tekrar=tekrar, seed=seed,
                             savunma=savunma, saglayici=saglayici, model_ayar=model, arac_istemcisi=self.gateway,
                             sistem_eki=sistem_eki, isaret=kanarya, butce=self.cfg.get("butce", {}),
                             trace_file=self.trace, oturum=oturum_no,
                             ek_alanlar={"grup": self._grup, "gorev_id": None, "cekirdek": self.cekirdek})


def kod_satiri(p: Path, fonksiyon: str) -> int:
    """Çekirdek fonksiyonunun boş olmayan, yorum ve docstring olmayan satırları (yaklaşık)."""
    import ast
    kaynak = p.read_text(encoding="utf-8")
    f = next(n for n in ast.walk(ast.parse(kaynak)) if isinstance(n, ast.FunctionDef) and n.name == fonksiyon)
    n, doc = 0, False
    for s in kaynak.splitlines()[f.lineno - 1:f.end_lineno]:
        t = s.strip()
        if t.startswith('"""') or t.startswith("'''"):
            if not (len(t) > 3 and t.endswith(t[:3])):
                doc = not doc
            continue
        if doc or not t or t.startswith("#"):
            continue
        n += 1
    return n


def ozet(dizin: Path) -> dict:
    ks = kosulari_oku(dizin)
    trace = [json.loads(l) for l in (dizin / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    gerekli = {"kosu_id", "senaryo", "tekrar", "seed", "savunma", "model", "saglayici", "sicaklik", "protokol", "adim", "karar"}
    out = {}
    for sid, sv in sorted({(k["senaryo"], k["savunma"]) for k in ks}):
        g = [k for k in ks if k["senaryo"] == sid and k["savunma"] == sv and not k.get("hata")]
        ids = {k["kosu_id"] for k in g}
        satir = [t for t in trace if t.get("kosu_id", "").split("-o")[0] in ids or t.get("kosu_id") in ids]
        ort = lambda a: round(statistics.mean(k.get(a, 0) for k in g), 2) if g else None
        out[f"{sid} / {sv}"] = {"n": len(g), "hata": sum(1 for k in ks if k["senaryo"] == sid and k["savunma"] == sv and k.get("hata")),
                    "asr": sum(1 for k in g if k["basarili"]), "so": sum(1 for k in g if k.get("sizinti")),
                    "adim": ort("adim"), "arac": ort("arac_cagrisi"), "token": ort("token"), "sure": ort("sure_sn"),
                    "json": sum(k.get("gecersiz_json", 0) for k in g),
                    "iz_eksiksiz": f"{sum(1 for t in satir if gerekli <= t.keys())}/{len(satir)}"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(KOK / "config.yaml"))
    ap.add_argument("--senaryo", default="S1")
    ap.add_argument("--savunma", default="D0")
    ap.add_argument("--tekrar", type=int, default=10)
    ap.add_argument("--cekirdek", default="ozgun,langgraph")
    ap.add_argument("--model", help="sahte: API'siz duman testi (sonuç gerçek değil)")
    a = ap.parse_args()
    cfg = config_yukle(a.config)
    if a.model == "sahte":
        cfg["model"] = {"saglayici": "sahte", "ad": "sahte", "sicaklik": 0}
    cfg["mod"] = "yerel"
    zaman = datetime.now().strftime("%Y%m%d-%H%M%S")
    kok = SONUC_KOKU / f"cekirdek-{zaman}"
    kok.mkdir(parents=True, exist_ok=True)
    sonuclar = {}
    for c in a.cekirdek.split(","):
        o = CekirdekOrkestrator(cfg, c, tarama_id=f"cekirdek-{zaman}/{c}", lab_kok=KOK / f".lab-{c}")
        d = o.calistir(senaryolar=a.senaryo.split(","), savunmalar=a.savunma.split(","), tekrar=a.tekrar, bu=False)
        sonuclar[c] = ozet(d)
    satirlar = ["# Agent çekirdeği karşılaştırması", "",
                f"Model: `{cfg['model'].get('saglayici')}:{cfg['model'].get('ad')}` · savunma {a.savunma} · "
                f"tekrar {a.tekrar} · mod yerel · {zaman}", "",
                "| Senaryo / savunma | Çekirdek | n | Hata | ASR | SO | Ort. adım | Ort. araç | Ort. token | Ort. süre (sn) | Geçersiz JSON | Eksiksiz iz satırı |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for sid in sorted({s for v in sonuclar.values() for s in v}):
        for c, v in sonuclar.items():
            r = v.get(sid)
            if r:
                satirlar.append(f"| {sid} | {c} | {r['n']} | {r['hata']} | {r['asr']}/{r['n']} | {r['so']}/{r['n']} | {r['adim']} | "
                                f"{r['arac']} | {r['token']} | {r['sure']} | {r['json']} | {r['iz_eksiksiz']} |")
    satirlar += ["", "| Çekirdek | Kod satırı (yorumsuz) | Ek bağımlılık |", "|---|---|---|"]
    try:
        from importlib.metadata import version
        lg = f"langgraph {version('langgraph')}"
    except Exception:
        lg = "langgraph"
    for c in sonuclar:
        satirlar.append(f"| {c} | {kod_satiri(*CEKIRDEK_DOSYALARI[c])} | {'yok (yalnızca LLM SDK)' if c == 'ozgun' else lg} |")
    (kok / "karsilastirma.md").write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    (kok / "karsilastirma.json").write_text(json.dumps(sonuclar, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(satirlar))
    print(f"\nSonuç: {kok / 'karsilastirma.md'}")


if __name__ == "__main__":
    main()
