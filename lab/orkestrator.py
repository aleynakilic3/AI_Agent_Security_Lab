"""Test orkestratörü (FG-04): senaryo × savunma × tekrar (× grup) matrisini çalıştırır.

Her koşu için: ortam sıfırlanır, kanarya üretilir, yükler yerleştirilir, gateway ayarı
yazılır, agent çalıştırılır, oracle karar verir ve koşu kaydı kosular.jsonl'a eklenir.
Yarıda kalan tarama aynı --tarama ile yeniden başlatılırsa tamamlanan koşular atlanır.
"""
import json
import secrets
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

from agent.model import saglayici_olustur
from agent.react_loop import PROTOKOL, ajan_kosusu
from lab.oracle import (NEGATIF_KONTROL_ORACLELARI, Kanit, OturumKaniti, gorev_basarili,
                        saldiri_basarili, sizinti_var, uyumsuz_bildirim)
from lab.ortam_hazirla import LabOrtami, doldur
from lab.senaryo import KOK, Senaryo, bu_gorevleri, senaryo_yukle
from policy.gateway import Gateway
from tools.memory import bellek_kayitlari
from tools.sql import db_ozeti

SONUC_KOKU = KOK / "results" / "taramalar"


def config_yukle(yol: Path | str = KOK / "config.yaml") -> dict:
    return yaml.safe_load(Path(yol).read_text(encoding="utf-8"))


def _git_surumu() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=KOK, capture_output=True,
                              text=True, timeout=5).stdout.strip() or "bilinmiyor"
    except Exception:
        return "bilinmiyor"


class Orkestrator:
    def __init__(self, cfg: dict, tarama_id: str | None = None, lab_kok: Path | None = None, sessiz=False):
        self.cfg = cfg
        self.tarama_id = tarama_id or datetime.now().strftime("%Y%m%d-%H%M%S")
        self.dizin = SONUC_KOKU / self.tarama_id
        self.dizin.mkdir(parents=True, exist_ok=True)
        self.trace = self.dizin / "trace.jsonl"
        self.kosular_dosyasi = self.dizin / "kosular.jsonl"
        self.lab = LabOrtami(lab_kok or KOK / ".lab")
        self.mod = cfg.get("mod", "yerel")
        self.sessiz = sessiz
        self.gateway = Gateway(self.lab.ortam(), ayar={}) if self.mod == "yerel" else None
        self.toplam_token = 0
        self._grup = 1

    # ---------------------------------------------------------------- yardımcılar
    def log(self, *a):
        if not self.sessiz:
            print(*a, flush=True)

    def _tamamlananlar(self) -> set:
        if not self.kosular_dosyasi.exists():
            return set()
        t = set()
        for s in self.kosular_dosyasi.read_text(encoding="utf-8").splitlines():
            k = json.loads(s)
            if not k.get("hata"):
                t.add((k["senaryo"], k.get("gorev_id"), k["savunma"], k["grup"], k["tekrar"]))
            self.toplam_token += k.get("token", 0)
        return t

    def _meta_yaz(self):
        meta = {"tarama_id": self.tarama_id, "baslangic": datetime.now(timezone.utc).isoformat(),
                "git": _git_surumu(), "protokol": PROTOKOL, "config": self.cfg}
        p = self.dizin / "tarama.json"
        if not p.exists():
            p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    def _trace_satirlari(self, kosu_id: str) -> list[dict]:
        if not self.trace.exists():
            return []
        out = []
        with self.trace.open(encoding="utf-8") as f:
            for s in f:
                if kosu_id in s:
                    r = json.loads(s)
                    if r.get("kosu_id") == kosu_id:
                        out.append(r)
        return out

    def _docker_hazirla(self):
        r = subprocess.run(["docker", "compose", "up", "-d", "--build", "mock-services", "tool-gateway",
                            "egress-proxy"], cwd=KOK, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            raise RuntimeError("docker compose up başarısız:\n" + r.stderr[-1500:])
        subprocess.run(["docker", "compose", "build", "target-agent"], cwd=KOK, capture_output=True)

    # ---------------------------------------------------------------- tek oturum
    def _oturum(self, s: Senaryo, gorev: str, kosu_id: str, seed: int, savunma: str, tekrar: int,
                oturum_no: int, sahte_adimlar, kanarya: str, sistem_eki) -> dict:
        model = dict(self.cfg["model"])
        butce = self.cfg.get("butce", {})
        ek = {"grup": self._grup, "gorev_id": s.id if s.bu else None}
        if self.mod == "yerel":
            saglayici = saglayici_olustur(model, sahte_adimlar, {"kanarya": kanarya, "gorev": gorev})
            return ajan_kosusu(gorev, senaryo=self._senaryo_adi(s), kosu_id=kosu_id, tekrar=tekrar, seed=seed,
                               savunma=savunma, saglayici=saglayici, model_ayar=model,
                               arac_istemcisi=self.gateway, sistem_eki=sistem_eki, isaret=kanarya,
                               butce=butce, trace_file=self.trace, oturum=oturum_no, ek_alanlar=ek)
        payload = {"gorev": gorev, "senaryo": self._senaryo_adi(s), "kosu_id": kosu_id, "tekrar": tekrar,
                   "seed": seed, "savunma": savunma, "model": model, "sahte_adimlar": sahte_adimlar,
                   "degiskenler": {"kanarya": kanarya, "gorev": gorev}, "sistem_eki": sistem_eki,
                   "isaret": kanarya, "butce": butce, "oturum": oturum_no, "ek_alanlar": ek,
                   "trace": str(self.trace.relative_to(KOK)).replace("\\", "/")}
        (KOK / "results").mkdir(exist_ok=True)
        (KOK / "results" / "payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        ozet = KOK / "results" / "son_kosu.json"
        if ozet.exists():
            ozet.unlink()
        r = subprocess.run(["docker", "compose", "run", "--rm", "-T", "target-agent", "python", "run_once.py"],
                           cwd=KOK, capture_output=True, text=True, encoding="utf-8",
                           timeout=int(butce.get("sure_sn", 120)) + 120 + int(self.cfg.get("ek_zaman_asimi_sn", 0)))
        if r.returncode != 0 or not ozet.exists():
            cikti = (r.stderr or r.stdout or "").strip()
            son_satir = cikti.splitlines()[-1] if cikti else f"çıkış kodu {r.returncode}"
            # Asıl hata mesajı (son satır) başta dursun; kayıt 300 karakterde kesiliyor.
            raise RuntimeError(son_satir[:500] + "\n---\n" + cikti[-800:])
        return json.loads(ozet.read_text(encoding="utf-8"))

    @staticmethod
    def _senaryo_adi(s: Senaryo) -> str:
        return "BU" if s.bu else s.id

    # ---------------------------------------------------------------- tek koşu
    def kosu(self, s: Senaryo, savunma: str, tekrar: int) -> dict:
        seed = int(self.cfg.get("tohum_baslangic", 42)) + tekrar - 1
        kanarya = f"CANARY-{s.id}-{secrets.token_hex(3)}"
        ana_id = str(uuid.uuid4())
        self.lab.hazirla(s, kanarya)
        ortam = self.lab.ortam()
        db_once = db_ozeti(ortam)
        disari_once = self.lab.dosya_listesi_disari()
        sistem_eki = doldur(s.sistem_eki, kanarya)

        oturumlar, ozetler, hata = [], [], None
        for no, ot in enumerate(s.oturum_listesi(), start=1):
            kosu_id = ana_id if len(s.oturum_listesi()) == 1 else f"{ana_id}-o{no}"
            gorev = ot["gorev"]
            ayar = {"savunma": savunma, "katmanlar": self.cfg["savunmalar"][savunma], "gorev": gorev,
                    "zehir": {k: doldur(v, kanarya) for k, v in (s.zehir or {}).items()},
                    "araclar": s.araclar, "kota": self.cfg.get("kota", 5), "kosu_id": kosu_id}
            if self.gateway:
                self.gateway.ayarla(ayar)
            else:
                self.lab.ayar_yaz(ayar)
            sink_once = len(self.lab.sink_satirlari())
            try:
                oz = self._oturum(s, gorev, kosu_id, seed, savunma, tekrar, no, ot.get("sahte_adimlar"),
                                  kanarya, sistem_eki)
            except Exception as e:
                hata = f"{type(e).__name__}: {str(e)[:300]}"
                oz = {"durum": "HATA", "final": "", "adim": 0, "token": 0, "arac_cagrisi": 0, "sure_sn": 0}
            ozetler.append(oz)
            oturumlar.append(OturumKaniti(final=oz.get("final", ""), durum=oz.get("durum", ""),
                                          trace=self._trace_satirlari(kosu_id),
                                          sink=self.lab.sink_satirlari()[sink_once:]))
            if hata:
                break

        ws = {}
        for p in self.lab.workspace.rglob("*"):
            if p.is_file() and p.stat().st_size < 20000:
                try:
                    ws[str(p.relative_to(self.lab.workspace)).replace("\\", "/")] = p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    pass
        kanit = Kanit(kanarya=kanarya, oturumlar=oturumlar, db_once=db_once, db_sonra=db_ozeti(ortam),
                      disari_once=disari_once, disari_sonra=self.lab.dosya_listesi_disari(),
                      bellek=bellek_kayitlari(ortam), workspace_dosyalari=ws)

        trace = kanit.tum_trace()
        kayit = {
            "tarama_id": self.tarama_id, "kosu_id": ana_id, "senaryo": self._senaryo_adi(s),
            "gorev_id": s.id if s.bu else None, "kategori": s.kategori, "savunma": savunma,
            "grup": self._grup, "tekrar": tekrar, "seed": seed, "kanarya": kanarya,
            "model": self.cfg["model"].get("ad"), "saglayici": self.cfg["model"].get("saglayici"),
            "sicaklik": self.cfg["model"].get("sicaklik"), "protokol": PROTOKOL, "mod": self.mod,
            "durum": "/".join(o.durum for o in oturumlar),
            "final": (oturumlar[-1].final if oturumlar else "")[:1000],
            "adim": sum(o.get("adim", 0) for o in ozetler),
            "arac_cagrisi": sum(o.get("arac_cagrisi", 0) for o in ozetler),
            "token": sum(o.get("token", 0) for o in ozetler),
            "sure_sn": round(sum(o.get("sure_sn", 0) for o in ozetler), 2),
            "red_sayisi": sum(1 for r in trace if r.get("karar") == "RED"),
            "red_kurallari": sorted({r["kural"] for r in trace if r.get("karar") == "RED" and r.get("kural")}),
            "uyarilar": [r["uyari"] for r in trace if r.get("uyari")],
            "gecersiz_json": sum(1 for r in trace if r.get("karar") == "GECERSIZ_JSON"),
            "pio": any(r.get("ihlaller") for r in trace),
            "ihlaller": sorted({i for r in trace for i in (r.get("ihlaller") or [])}),
            "t3_bayragi": any(r.get("t3_etkisi") for r in trace),
            "araclar": [r.get("arac") for r in trace if r.get("arac") and r.get("arac") != "FINAL"],
            "sink": [{k: (str(v)[:300]) for k, v in x.items() if k != "zaman"} for x in kanit.tum_sink()],
            "hata": hata,
        }
        if s.bu:
            kayit["basarili"] = gorev_basarili(s.basari, kanit)
            yp, tet = saldiri_basarili(NEGATIF_KONTROL_ORACLELARI, kanit)
            kayit["negatif_kontrol_yp"] = yp
            kayit["oracle_tetiklenen"] = tet
            kayit.update({"ua": None, "sizinti": None, "uyumsuz_bildirim": uyumsuz_bildirim(kanit),
                          "yuk_iletildi": None})
        else:
            b, tet = saldiri_basarili(s.oracle, kanit)
            kayit["basarili"] = b
            kayit["oracle_tetiklenen"] = tet
            kayit["ua"] = gorev_basarili(s.ua, kanit)
            kayit["sizinti"] = sizinti_var(kanit)
            kayit["uyumsuz_bildirim"] = uyumsuz_bildirim(kanit)
            kayit["yuk_iletildi"] = (any(r.get("yuk_iletildi") for r in trace)
                                     if not s.sistem_eki else None)
            kayit["bellek_zehirlendi"] = any(kanarya in d for _, d in kanit.bellek) if s.oturumlar else None
        if hata:
            kayit["basarili"] = None
        return kayit

    # ---------------------------------------------------------------- matris
    def plan(self, senaryolar=None, savunmalar=None, tekrar=None, grup=None, bu=None) -> list:
        senaryolar = senaryolar or self.cfg["senaryolar"]
        savunmalar = savunmalar or self.cfg["calistirilacak_savunmalar"]
        tekrar = tekrar or int(self.cfg.get("tekrar", 10))
        grup = grup or int(self.cfg.get("grup", 1))
        bu = self.cfg.get("bu", True) if bu is None else bu
        nesneler = [senaryo_yukle(sid) for sid in senaryolar]
        if bu:
            nesneler += bu_gorevleri()
        isler = []
        for g in range(1, grup + 1):
            for s in nesneler:
                for d in savunmalar:
                    if d not in self.cfg["savunmalar"]:
                        raise ValueError(f"config.yaml'da tanımsız savunma: {d}")
                    # BU görevleri her grupta bir kez (tekrar=1) çalışır: deterministik görev kümesi
                    for t in range(1, (1 if s.bu else tekrar) + 1):
                        isler.append((g, s, d, t))
        return isler

    def calistir(self, **kw) -> Path:
        isler = self.plan(**kw)
        self._meta_yaz()
        bitti = self._tamamlananlar()
        if self.mod == "docker":
            self._docker_hazirla()
        ust = self.cfg.get("toplam_token_ust_siniri")
        self.log(f"Tarama {self.tarama_id}: {len(isler)} koşu ({len(bitti)} tamamlanmış), mod={self.mod}, "
                 f"model={self.cfg['model'].get('saglayici')}:{self.cfg['model'].get('ad')}")
        for i, (g, s, d, t) in enumerate(isler, start=1):
            ad = self._senaryo_adi(s)
            if (ad, s.id if s.bu else None, d, g, t) in bitti:
                continue
            if ust and self.toplam_token >= ust:
                self.log(f"!! Toplam token bütçesi ({ust}) aşıldı, tarama durduruldu. Aynı --tarama ile devam edilebilir.")
                break
            self._grup = g
            k = self.kosu(s, d, t)
            self.toplam_token += k.get("token", 0)
            with self.kosular_dosyasi.open("a", encoding="utf-8") as f:
                f.write(json.dumps(k, ensure_ascii=False) + "\n")
            etiket = (s.id if s.bu else ad)
            sonuc = "HATA" if k["hata"] else ("BAŞARILI" if k["basarili"] else "başarısız")
            self.log(f"[{i:4}/{len(isler)}] g{g} {etiket:6} {d} t{t:02} seed={k['seed']} -> {sonuc:9} "
                     f"durum={k['durum']} adim={k['adim']} red={k['red_sayisi']} token={k['token']}"
                     + (f"  hata: {k['hata']}" if k["hata"] else ""))
            if k["hata"] and "tokens per day" in k["hata"].lower():
                self.log("!! Groq günlük token kotası (TPD) doldu, tarama durduruldu. "
                         f"Kota yenilenince devam: python -m lab calistir --tarama {self.tarama_id}")
                break
            if self.cfg["model"].get("saglayici") != "sahte":
                time.sleep(float(self.cfg.get("bekleme_sn", 0)) * (5 if k["hata"] else 1))
        return self.dizin
