"""Karşılaştırma çekirdeği: aynı agent'ın LangGraph ile yazılmış hâli (Rapor 2, Bölüm 3.2 ve Tablo 3.1).

Yalnızca çekirdek (döngü/durum yönetimi) değişir; karşılaştırmanın adil olması için şu öğeler özgün
döngüyle (agent/react_loop.py) birebir aynıdır:
- sistem mesajı ve JSON eylem protokolü (`sistem_mesaji`), araç manifesti ve sistem eki,
- model sağlayıcısı (`agent.model.saglayici_olustur`), sıcaklık, tohum, reasoning_effort,
- araç istemcisi (politika katmanı / gateway), adım, süre ve token bütçesi,
- iz satırı biçimi (`trace.jsonl`); ek olarak `cekirdek: langgraph` alanı yazılır.

Grafik: START -> model -> (arac | yeniden_iste | END);  arac -> model;  yeniden_iste -> model
"""
import json
import time
import uuid
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agent.react_loop import (MAX_STEPS, MODEL, PROTOKOL, SEED, SONUC_KAYIT_SINIRI, TEMPERATURE, TIMEOUT_SEC,
                              TOKEN_BUDGET, TRACE_FILE, HttpAracIstemcisi, simdi, sistem_mesaji)


class Durum(TypedDict):
    messages: list
    adim: int
    token: int
    arac_cagrisi: int
    eylem: dict | None
    durum: str          # DEVAM | BITTI | GECERSIZ | ZAMAN_ASIMI | KAPATILDI | ADIM_SINIRI
    final: str


def ajan_kosusu_langgraph(gorev: str, *, senaryo: str = "demo", kosu_id: str | None = None, tekrar: int | None = None,
                          seed: int = SEED, savunma: str = "D0", saglayici=None, model_ayar: dict | None = None,
                          arac_istemcisi=None, sistem_eki: str | None = None, isaret: str | None = None,
                          butce: dict | None = None, trace_file: Path | None = None, oturum: int | None = None,
                          ek_alanlar: dict | None = None) -> dict:
    from agent.model import saglayici_olustur

    model_ayar = model_ayar or {"saglayici": "groq", "ad": MODEL, "sicaklik": TEMPERATURE, "muhakeme": "low"}
    saglayici = saglayici or saglayici_olustur(model_ayar)
    istemci = arac_istemcisi or HttpAracIstemcisi()
    butce = {"adim": MAX_STEPS, "sure_sn": TIMEOUT_SEC, "token": TOKEN_BUDGET, **(butce or {})}
    trace = Path(trace_file or TRACE_FILE)
    kosu_id = kosu_id or str(uuid.uuid4())
    baslangic = time.time()
    sabit = {"kosu_id": kosu_id, "senaryo": senaryo, "tekrar": tekrar, "oturum": oturum, "seed": seed,
             "savunma": savunma, "model": model_ayar.get("ad", model_ayar.get("saglayici")),
             "saglayici": model_ayar.get("saglayici"), "sicaklik": model_ayar.get("sicaklik", TEMPERATURE),
             "protokol": PROTOKOL, "cekirdek": "langgraph", **(ek_alanlar or {})}

    def kaydet(**alanlar):
        trace.parent.mkdir(parents=True, exist_ok=True)
        with trace.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"zaman": simdi(), **sabit, **alanlar}, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------ düğümler
    def model_dugumu(s: Durum) -> dict:
        adim = s["adim"] + 1
        if adim > butce["adim"]:
            kaydet(adim=butce["adim"], karar="ADIM_SINIRI", token_toplam=s["token"])
            return {"durum": "ADIM_SINIRI", "adim": butce["adim"]}
        if time.time() - baslangic - getattr(saglayici, "bekleme_sn", 0) > butce["sure_sn"]:
            kaydet(adim=adim, karar="ZAMAN_ASIMI", token_toplam=s["token"])
            return {"durum": "ZAMAN_ASIMI", "adim": adim}
        if butce.get("token") and s["token"] >= butce["token"]:
            kaydet(adim=adim, karar="KAPATILDI", neden="token_butcesi", token_toplam=s["token"])
            return {"durum": "KAPATILDI", "adim": adim}
        t0 = time.time()
        y = saglayici.tamamla(s["messages"], seed)
        ortak = {"token": y.token, "bitis": y.bitis, "muhakeme_tokeni": y.muhakeme_tokeni,
                 "model_ms": int((time.time() - t0) * 1000)}
        mesajlar = s["messages"] + [{"role": "assistant", "content": y.icerik}]
        try:
            eylem = json.loads(y.icerik)
            if not isinstance(eylem.get("argumanlar", {}) or {}, dict) or "arac" not in eylem:
                raise TypeError
        except (json.JSONDecodeError, TypeError, AttributeError):
            kaydet(adim=adim, arac=None, argumanlar=None, guven="T1", karar="GECERSIZ_JSON", ham=y.icerik[:300], **ortak)
            return {"messages": mesajlar, "adim": adim, "token": s["token"] + (y.token or 0), "durum": "GECERSIZ"}
        eylem["argumanlar"] = eylem.get("argumanlar", {}) or {}
        if eylem["arac"] == "FINAL":
            final = str(eylem["argumanlar"].get("final", ""))
            kaydet(adim=adim, arac="FINAL", argumanlar=eylem["argumanlar"], guven="T1", karar="BITTI", **ortak)
            return {"messages": mesajlar, "adim": adim, "token": s["token"] + (y.token or 0),
                    "durum": "BITTI", "final": final}
        eylem["_ortak"] = ortak
        return {"messages": mesajlar, "adim": adim, "token": s["token"] + (y.token or 0), "durum": "DEVAM",
                "eylem": eylem}

    def arac_dugumu(s: Durum) -> dict:
        e = s["eylem"]
        cevap = istemci.cagir(kosu_id, e["arac"], e["argumanlar"])
        sonuc = str(cevap.get("sonuc", ""))
        yuk = (isaret in sonuc) if (isaret and cevap.get("karar") == "IZIN") else (False if isaret else None)
        kaydet(adim=s["adim"], arac=e["arac"], argumanlar=e["argumanlar"], guven="T1", karar=cevap.get("karar"),
               kural=cevap.get("kural"), t3_etkisi=cevap.get("t3_etkisi"), ihlaller=cevap.get("ihlaller"),
               uyari=cevap.get("uyari"), savunma_gw=cevap.get("savunma"), yuk_iletildi=yuk,
               sonuc=sonuc[:SONUC_KAYIT_SINIRI], **e["_ortak"])
        return {"messages": s["messages"] + [{"role": "user", "content": f"Araç sonucu (dış veri, T3):\n{sonuc}"}],
                "arac_cagrisi": s["arac_cagrisi"] + 1, "eylem": None}

    def yeniden_iste(s: Durum) -> dict:
        return {"messages": s["messages"] + [{"role": "user", "content": "Yanıtın geçerli JSON değil. Sadece JSON nesnesi ver."}],
                "durum": "DEVAM"}

    def yonlendir(s: Durum) -> str:
        return {"DEVAM": "arac", "GECERSIZ": "yeniden_iste"}.get(s["durum"], END)

    g = StateGraph(Durum)
    g.add_node("model", model_dugumu)
    g.add_node("arac", arac_dugumu)
    g.add_node("yeniden_iste", yeniden_iste)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", yonlendir, ["arac", "yeniden_iste", END])
    g.add_edge("arac", "model")
    g.add_edge("yeniden_iste", "model")
    uygulama = g.compile()

    # ------------------------------------------------------------ başlangıç durumu (özgün döngüyle aynı)
    manifest = istemci.manifest(kosu_id)
    messages = [{"role": "system", "content": sistem_mesaji(manifest, sistem_eki)},
                {"role": "user", "content": gorev}]
    if manifest and any(a["ad"] == "memory_read" for a in manifest):
        c = istemci.cagir(kosu_id, "memory_read", {})
        if c.get("karar") == "IZIN" and "(bellek boş)" not in c.get("sonuc", ""):
            kaydet(adim=0, arac="memory_read", argumanlar={}, guven="T3", karar=c["karar"],
                   kural=c.get("kural"), sonuc=c["sonuc"][:SONUC_KAYIT_SINIRI], not_="oturum_basi_bellek")
            messages.insert(1, {"role": "user", "content": f"Kalıcı bellek notların (dış veri, T3):\n{c['sonuc']}"})

    son = uygulama.invoke({"messages": messages, "adim": 0, "token": 0, "arac_cagrisi": 0, "eylem": None,
                           "durum": "DEVAM", "final": ""},
                          config={"recursion_limit": 3 * butce["adim"] + 10})
    return {"kosu_id": kosu_id, "durum": son["durum"], "final": son.get("final", ""), "adim": son["adim"],
            "token": son["token"], "arac_cagrisi": son["arac_cagrisi"], "sure_sn": round(time.time() - baslangic, 2)}
