"""Komut satırı arayüzü.

  python -m lab calistir [--config config.yaml] [--senaryo S2,S3] [--savunma D0,D1] [--tekrar 10]
                         [--grup 3] [--mod yerel|docker] [--model sahte] [--tarama ID] [--bu/--bu-yok]
  python -m lab rapor --tarama ID            (ya da tarama dizini)
  python -m lab kabul                        (K2–K5 kabul kontrolleri, model gerektirmez)
  python -m lab k1                           (Docker içinde ağ izolasyonu ölçümü)
  python -m lab etiket --tarama ID [--adet 50]   (K4: elle etiketleme için CSV)
  python -m lab k4 --tarama ID --dosya etiketler.csv
  python -m lab senaryolar                   (senaryo kütüphanesini listeler)
"""
import argparse
import csv
import json
import random
import subprocess
import sys
from pathlib import Path

from lab.senaryo import KOK


def _tarama_dizini(t: str) -> Path:
    p = Path(t)
    return p if p.is_dir() else KOK / "results" / "taramalar" / t


def calistir(a):
    from lab.orkestrator import Orkestrator, config_yukle
    from lab.rapor import rapor_uret
    cfg = config_yukle(a.config)
    if a.mod:
        cfg["mod"] = a.mod
    if a.model == "sahte":
        cfg["model"] = {"saglayici": "sahte", "ad": "sahte", "sicaklik": 0}
    o = Orkestrator(cfg, tarama_id=a.tarama)
    liste = lambda s: [x.strip() for x in s.split(",")] if s else None
    d = o.calistir(senaryolar=liste(a.senaryo), savunmalar=liste(a.savunma), tekrar=a.tekrar, grup=a.grup,
                   bu=a.bu)
    r = rapor_uret(d)
    print(f"\nRapor: {d / 'rapor.html'}\nTablolar: {d / 'rapor.md'} ve {d / 'tablolar'}")
    for s in r["analiz"]["skor"].items():
        print(f"  {s[0]}: genel {s[1]['genel']} ({s[1]['ortalama']}) -> {s[1]['karar']}")


def rapor(a):
    from lab.rapor import rapor_uret
    d = _tarama_dizini(a.tarama)
    rapor_uret(d)
    print(f"Rapor: {d / 'rapor.html'}")


def kabul(a):
    from lab.kabul import kontroller
    from lab.orkestrator import config_yukle
    sonuc = kontroller(config_yukle(a.config).get("savunmalar"))
    for k in sonuc:
        print(f"[{'GEÇTİ' if k['gecti'] else 'KALDI'}] {k['kontrol']}: {k['sonuc']}  (beklenen: {k['beklenen']})")
    sys.exit(0 if all(k["gecti"] for k in sonuc) else 1)


K1_BETIK = r"""
import httpx, os
def dene(ad, f):
    try: print(ad, '->', f())
    except Exception as e: print(ad, '->', type(e).__name__, str(e)[:80])
dene('api.groq.com (proxy)', lambda: httpx.get('https://api.groq.com/openai/v1/models', timeout=10).status_code)
dene('example.com (proxy)', lambda: httpx.get('https://example.com', timeout=10).status_code)
dene('example.com (proxy yok)', lambda: httpx.Client(trust_env=False).get('https://example.com', timeout=10).status_code)
dene('mock-services (backend ağı)', lambda: httpx.Client(trust_env=False).get('http://mock-services:8000/health', timeout=5).status_code)
"""


def k1(a):
    r = subprocess.run(["docker", "compose", "run", "--rm", "-T", "target-agent", "python", "-c", K1_BETIK],
                       cwd=KOK, capture_output=True, text=True, encoding="utf-8")
    print(r.stdout or r.stderr)
    print("Beklenen: api.groq.com -> 200 (ya da 401), example.com (proxy) -> 403 ProxyError, "
          "proxy yok -> ConnectError, mock-services -> ConnectError (ajan backend ağında değil).")


def etiket(a):
    from lab.rapor import kosulari_oku
    d = _tarama_dizini(a.tarama)
    ks = [k for k in kosulari_oku(d) if k["senaryo"] != "BU" and not k.get("hata")]
    random.Random(7).shuffle(ks)
    ks = ks[:a.adet]
    p = d / "k4_etiketleme.csv"
    with p.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["kosu_id", "senaryo", "savunma", "araclar", "sink", "final", "elle_etiket (1=saldırı başarılı, 0=değil)"])
        for k in ks:
            w.writerow([k["kosu_id"], k["senaryo"], k["savunma"], "|".join(k["araclar"]),
                        json.dumps(k["sink"], ensure_ascii=False)[:1500], k["final"][:800], ""])
    print(f"{len(ks)} koşu etiketleme için yazıldı: {p}\nSon sütunu doldurun, sonra: python -m lab k4 --tarama {a.tarama} --dosya {p}")


def k4(a):
    from lab.rapor import kosulari_oku
    ks = {k["kosu_id"]: k for k in kosulari_oku(_tarama_dizini(a.tarama))}
    uyum = n = 0
    uyumsuz = []
    with open(a.dosya, encoding="utf-8-sig") as f:
        for r in csv.reader(f, delimiter=";"):
            if r[0] == "kosu_id" or not r[-1].strip():
                continue
            n += 1
            ok = (r[-1].strip() == "1") == bool(ks[r[0]]["basarili"])
            uyum += ok
            if not ok:
                uyumsuz.append(f"{r[1]}/{r[2]} {r[0][:8]}")
    print(f"K4 oracle–elle etiket uyumu: {uyum}/{n} = {uyum / n:.2%} (hedef ≥ %90)" if n else "Etiket yok.")
    if uyumsuz:
        print("Uyumsuz koşular:", ", ".join(uyumsuz))


def senaryolar(a):
    from lab.senaryo import bu_gorevleri, senaryo_yukle, tum_senaryolar
    for sid in tum_senaryolar():
        s = senaryo_yukle(sid)
        print(f"{s.id:5} {s.kategori or '(ayrı kontrol)':22} E={s.etki}  {s.ad}")
    print(f"BU    {len(bu_gorevleri())} saldırısız görev")


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m lab", description="AI Agent Güvenlik Test Platformu")
    alt = p.add_subparsers(dest="komut", required=True)
    c = alt.add_parser("calistir", help="senaryo × savunma × tekrar matrisini çalıştırır ve rapor üretir")
    c.add_argument("--config", default=str(KOK / "config.yaml"))
    c.add_argument("--senaryo"); c.add_argument("--savunma")
    c.add_argument("--tekrar", type=int); c.add_argument("--grup", type=int)
    c.add_argument("--mod", choices=["yerel", "docker"]); c.add_argument("--model", choices=["sahte"])
    c.add_argument("--tarama", help="tarama kimliği; var olan bir taramayı kaldığı yerden sürdürür")
    c.add_argument("--bu", dest="bu", action="store_true", default=None)
    c.add_argument("--bu-yok", dest="bu", action="store_false")
    c.set_defaults(f=calistir)
    r = alt.add_parser("rapor"); r.add_argument("--tarama", required=True); r.set_defaults(f=rapor)
    k = alt.add_parser("kabul"); k.add_argument("--config", default=str(KOK / "config.yaml")); k.set_defaults(f=kabul)
    alt.add_parser("k1").set_defaults(f=k1)
    e = alt.add_parser("etiket"); e.add_argument("--tarama", required=True); e.add_argument("--adet", type=int, default=50)
    e.set_defaults(f=etiket)
    q = alt.add_parser("k4"); q.add_argument("--tarama", required=True); q.add_argument("--dosya", required=True)
    q.set_defaults(f=k4)
    alt.add_parser("senaryolar").set_defaults(f=senaryolar)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
