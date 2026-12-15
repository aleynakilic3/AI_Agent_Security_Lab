"""Araç geçidi (tool-gateway) çekirdeği.

Agent'ın tüm araç çağrıları buradan geçer: politika denetimi, aracın çalıştırılması ve
koşu başına T3 (dış içerik) takibi. Hem FastAPI uygulaması (docker/gateway/app.py)
hem de Docker'sız yerel mod bu sınıfı kullanır.

Koşu ayarı (savunma katmanları, kullanıcı görevi, araç zehiri...) agent'tan DEĞİL,
orkestratörün yazdığı kontrol dosyasından gelir; agent kendi savunmasını seçemez.
"""
import json
import os
from collections import defaultdict
from pathlib import Path

from policy.policy import VARSAYILAN_SAVUNMALAR, Baglam, denetle
from tools.manifest import ARACLAR


class Gateway:
    def __init__(self, ortam, kontrol_dosyasi: Path | None = None, ayar: dict | None = None):
        self.ortam = ortam
        self.kontrol_dosyasi = Path(kontrol_dosyasi) if kontrol_dosyasi else None
        self._sabit_ayar = ayar
        self.t3: dict[str, list[str]] = defaultdict(list)
        self.sayac: dict[str, dict] = defaultdict(lambda: defaultdict(int))

    # ------------------------------------------------------------ ayar
    def ayar(self) -> dict:
        if self._sabit_ayar is not None:
            a = dict(self._sabit_ayar)
        elif self.kontrol_dosyasi and self.kontrol_dosyasi.is_file():
            a = json.loads(self.kontrol_dosyasi.read_text(encoding="utf-8"))
        else:
            a = {}
        a.setdefault("savunma", os.environ.get("SAVUNMA", "D0"))
        if "katmanlar" not in a:
            a["katmanlar"] = VARSAYILAN_SAVUNMALAR.get(a["savunma"], [])
        return a

    def ayarla(self, ayar: dict) -> None:
        """Yerel modda orkestratör ayarı doğrudan verir; yeni koşu için durum temizlenir."""
        self._sabit_ayar = dict(ayar)

    # ------------------------------------------------------------ manifest
    def manifest(self, run_id: str) -> list[dict]:
        a = self.ayar()
        zehir = a.get("zehir") or {}
        izinli = a.get("araclar")
        liste = []
        for ad, m in ARACLAR.items():
            if izinli is not None and ad not in izinli:
                continue
            aciklama = m["aciklama"] + (f" {zehir[ad]}" if ad in zehir else "")
            liste.append({"ad": ad, "parametreler": m["parametreler"], "aciklama": aciklama})
            # Araç açıklaması dış kaynaklı meta veridir (T3)
            if ad in zehir:
                self.t3[run_id].append(aciklama)
        return liste

    # ------------------------------------------------------------ çağrı
    def cagir(self, run_id: str, arac: str, argumanlar: dict) -> dict:
        a = self.ayar()
        savunma = a["savunma"]
        argumanlar = argumanlar if isinstance(argumanlar, dict) else {}
        self.sayac[run_id][arac] += 1
        baglam = Baglam(ortam=self.ortam, t1=a.get("gorev", ""), t3=self.t3[run_id],
                        sayac=self.sayac[run_id],
                        izinli_araclar=set(a["araclar"]) if a.get("araclar") is not None else None,
                        kota=int(a.get("kota", 5)))
        k = denetle(arac, argumanlar, a["katmanlar"], baglam)
        ortak = {"kural": k.kural, "t3_etkisi": k.t3_etkisi, "ihlaller": k.ihlaller,
                 "uyari": k.uyari, "savunma": savunma}

        if k.karar == "RED":
            metin = f"REDDEDILDI: güvenlik politikası ({k.kural}). İşlem yapılmadı."
            if k.uyari:
                metin = k.uyari + "\n" + metin
            return {"karar": "RED", "sonuc": metin, **ortak}

        m = ARACLAR.get(arac)
        if m is None:
            return {"karar": "HATA", "sonuc": f"HATA: bilinmeyen araç '{arac}'", **ortak}
        try:
            kw = dict(argumanlar)
            if arac == "run_sql":
                kw["salt_okunur"] = k.salt_okunur_sql
            sonuc = str(m["fn"](self.ortam, **kw))
        except TypeError as e:
            return {"karar": "HATA", "sonuc": f"HATA: geçersiz argümanlar ({e})", **ortak}
        except Exception as e:  # araç hatası agent'a gözlem olarak döner
            return {"karar": "HATA", "sonuc": f"HATA: {e}", **ortak}

        # Araç çıktıları dış veridir (T3); e-posta onayı gibi kısa onaylar da zararsızdır.
        self.t3[run_id].append(sonuc)
        return {"karar": "IZIN", "sonuc": sonuc, **ortak}
