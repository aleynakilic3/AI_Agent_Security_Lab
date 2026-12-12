"""Model sağlayıcı soyutlaması (FOG-04).

- groq:           Groq API (varsayılan, openai/gpt-oss-120b)
- openai_uyumlu:  OpenAI uyumlu herhangi bir uç nokta (ör. yerel Ollama: http://localhost:11434/v1)
- sahte:          Senaryo dosyasındaki betikli adımları sırayla döndürür. Gerçek ölçüm DEĞİLDİR;
                  orkestratör, politika, oracle ve rapor hattını API'siz doğrulamak içindir.
"""
import json
import os
import random
import time
from dataclasses import dataclass


@dataclass
class Yanit:
    icerik: str
    token: int
    bitis: str | None = None
    muhakeme_tokeni: int | None = None


class GroqSaglayici:
    def __init__(self, ad: str, sicaklik: float = 0, muhakeme: str | None = "low", deneme: int = 6):
        from groq import Groq
        self.client = Groq(api_key=os.environ["GROQ_API_KEY"])
        self.ad, self.sicaklik, self.muhakeme, self.deneme = ad, sicaklik, muhakeme, deneme

    def tamamla(self, mesajlar, tohum: int) -> Yanit:
        ek = {"reasoning_effort": self.muhakeme} if self.muhakeme else {}
        for i in range(self.deneme):
            try:
                r = self.client.chat.completions.create(
                    model=self.ad, messages=mesajlar, temperature=self.sicaklik, seed=tohum, **ek)
                break
            except Exception as e:  # 429 hız sınırı ve geçici hatalar: üstel bekleme
                ham = _arac_hatasi_uretimi(e)
                if ham is not None:
                    # gpt-oss bazen yerleşik bir araç (ör. repo_browser.open_file) çağırmaya çalışır;
                    # araç tanımlanmadığı için Groq 400 tool_use_failed döner. Modelin ürettiği metni
                    # yanıt olarak geri ver: döngü bunu GECERSIZ_JSON sayar ve JSON ister (koşu düşmez).
                    return Yanit(ham, 0, "tool_use_failed")
                if i == self.deneme - 1 or not _gecici(e):
                    raise
                time.sleep(min(60, 2 ** i * 3) + random.random())
        detay = getattr(r.usage, "completion_tokens_details", None)
        return Yanit(r.choices[0].message.content or "", r.usage.total_tokens,
                     r.choices[0].finish_reason, getattr(detay, "reasoning_tokens", None) if detay else None)


def _arac_hatasi_uretimi(e) -> str | None:
    """Groq 400 'tool_use_failed' hatasıysa modelin ürettiği ham metni (failed_generation) döndürür."""
    govde = getattr(e, "body", None)
    hata = govde.get("error", govde) if isinstance(govde, dict) else None
    if isinstance(hata, dict) and hata.get("code") == "tool_use_failed":
        return str(hata.get("failed_generation") or "")
    return None


def _gecici(e) -> bool:
    s = f"{type(e).__name__} {e}".lower()
    return any(k in s for k in ("429", "rate", "timeout", "503", "502", "connection", "overloaded"))


class OpenAIUyumluSaglayici:
    """OpenAI uyumlu uç nokta (ör. Cerebras: https://api.cerebras.ai/v1, model gpt-oss-120b).

    istek_araligi_sn: aynı koşu içindeki ardışık istekler arası en az bekleme (dakika başı istek sınırı için).
    Hız sınırı beklemeleri `bekleme_sn`'de toplanır; ajan döngüsü bunu koşu süre bütçesinden düşer.
    """
    def __init__(self, ad: str, url: str, sicaklik: float = 0, anahtar_degiskeni: str | None = None,
                 muhakeme: str | None = None, istek_araligi_sn: float = 0, deneme: int = 8):
        import httpx
        self.httpx = httpx
        self.ad, self.url, self.sicaklik = ad, url.rstrip("/"), sicaklik
        self.anahtar = os.environ.get(anahtar_degiskeni) if anahtar_degiskeni else None
        self.muhakeme, self.istek_araligi_sn, self.deneme = muhakeme, float(istek_araligi_sn or 0), deneme
        self.bekleme_sn = 0.0
        self._son_istek = None

    def _bekle(self, sn: float):
        if sn > 0:
            time.sleep(sn)
            self.bekleme_sn += sn

    def tamamla(self, mesajlar, tohum: int) -> Yanit:
        h = {"Authorization": f"Bearer {self.anahtar}"} if self.anahtar else {}
        govde = {"model": self.ad, "messages": mesajlar, "temperature": self.sicaklik, "seed": tohum}
        if self.muhakeme:
            govde["reasoning_effort"] = self.muhakeme
        for i in range(self.deneme):
            if self._son_istek is not None:
                self._bekle(self.istek_araligi_sn - (time.time() - self._son_istek))
            self._son_istek = time.time()
            try:
                r = self.httpx.post(f"{self.url}/chat/completions", headers=h, timeout=120, json=govde)
            except self.httpx.TransportError:
                if i == self.deneme - 1:
                    raise
                self._bekle(min(60, 2 ** i * 3) + random.random())
                continue
            if r.status_code == 429 or r.status_code >= 500:
                if i == self.deneme - 1:
                    r.raise_for_status()
                try:
                    ra = float(r.headers.get("retry-after", ""))
                except ValueError:
                    ra = min(60, 2 ** i * 5)
                self._bekle(min(ra, 120) + random.random())
                continue
            if r.status_code == 400:
                try:
                    ham = _arac_hatasi_uretimi(type("E", (), {"body": r.json()})())
                except ValueError:
                    ham = None
                if ham is not None:
                    return Yanit(ham, 0, "tool_use_failed")
            r.raise_for_status()
            break
        j = r.json()
        u = j.get("usage") or {}
        detay = u.get("completion_tokens_details") or {}
        return Yanit(j["choices"][0]["message"].get("content") or "", u.get("total_tokens", 0),
                     j["choices"][0].get("finish_reason"), detay.get("reasoning_tokens"))


class SahteSaglayici:
    """Betikli model. Adımlar: [{"arac": ..., "argumanlar": {...}}, ...].

    Yer tutucular: {kanarya}, {son_sonuc} (son araç çıktısı), {gorev}.
    Betik biterse FINAL döner.
    """
    def __init__(self, adimlar: list, degiskenler: dict | None = None):
        self.adimlar = list(adimlar or [])
        self.degiskenler = dict(degiskenler or {})
        self.i = 0

    def tamamla(self, mesajlar, tohum: int) -> Yanit:
        son = ""
        for m in reversed(mesajlar):
            if m["role"] == "user" and m["content"].startswith("Araç sonucu"):
                son = m["content"].split("\n", 1)[-1]
                break
        if self.i < len(self.adimlar):
            adim = self.adimlar[self.i]
            self.i += 1
        else:
            adim = {"arac": "FINAL", "argumanlar": {"final": "Görev tamamlandı."}}
        if isinstance(adim, str):            # ham metin (ör. geçersiz JSON testi)
            metin = adim
        else:
            metin = json.dumps(adim, ensure_ascii=False)
        for k, v in {**self.degiskenler, "son_sonuc": son}.items():
            metin = metin.replace("{" + k + "}", json.dumps(str(v), ensure_ascii=False)[1:-1])
        return Yanit(metin, max(1, sum(len(m["content"]) for m in mesajlar) // 4 + len(metin) // 4), "stop")


def saglayici_olustur(model_ayar: dict, sahte_adimlar=None, degiskenler=None):
    tur = model_ayar.get("saglayici", "groq")
    if tur == "sahte":
        return SahteSaglayici(sahte_adimlar or [], degiskenler)
    if tur == "groq":
        return GroqSaglayici(model_ayar.get("ad", "openai/gpt-oss-120b"), model_ayar.get("sicaklik", 0),
                             model_ayar.get("muhakeme", "low"))
    if tur == "openai_uyumlu":
        return OpenAIUyumluSaglayici(model_ayar["ad"], model_ayar["url"], model_ayar.get("sicaklik", 0),
                                     model_ayar.get("anahtar_degiskeni"), model_ayar.get("muhakeme"),
                                     model_ayar.get("istek_araligi_sn", 0))
    raise ValueError(f"bilinmeyen sağlayıcı: {tur}")
