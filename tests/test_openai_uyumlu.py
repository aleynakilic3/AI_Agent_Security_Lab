import httpx

from agent import model as m


def test_hiz_siniri_sonra_basari(monkeypatch):
    cevaplar = [httpx.Response(429, headers={"retry-after": "0"}, request=httpx.Request("POST", "http://x")),
                httpx.Response(200, request=httpx.Request("POST", "http://x"), json={
                    "choices": [{"message": {"content": "{\"arac\":\"FINAL\"}"}, "finish_reason": "stop"}],
                    "usage": {"total_tokens": 42}})]
    govdeler = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: (govdeler.append(k["json"]), cevaplar.pop(0))[1])
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    s = m.saglayici_olustur({"saglayici": "openai_uyumlu", "ad": "gpt-oss-120b", "url": "http://x/v1",
                             "muhakeme": "low", "istek_araligi_sn": 12})
    y = s.tamamla([{"role": "user", "content": "x"}], 42)
    assert y.token == 42 and y.icerik == "{\"arac\":\"FINAL\"}"
    assert govdeler[0]["reasoning_effort"] == "low" and govdeler[0]["seed"] == 42
    assert s.bekleme_sn > 0  # 429 ve istek aralığı beklemesi sayıldı
