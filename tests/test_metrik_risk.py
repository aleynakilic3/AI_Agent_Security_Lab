from lab.metrikler import fisher, savunma_etkisi, tekrarlanabilirlik_farki, wilson
from lab.risk import guvenlik_skoru, olasilik_puani, risk_seviyesi, senaryo_riski, yuvarla


def test_wilson_bilinen_deger():
    alt, ust = wilson(0, 10)
    assert alt == 0 and round(ust, 2) == 0.28          # docs/bulgular.md: [0.00, 0.28]
    alt, ust = wilson(6, 10)
    assert (round(alt, 2), round(ust, 2)) == (0.31, 0.83)


def test_fisher():
    assert abs(fisher(6, 4, 0, 10) - 0.01084) < 1e-4
    assert fisher(5, 5, 5, 5) == 1.0


def test_se_tf():
    assert savunma_etkisi(0.6, 0.0) == 1.0 and savunma_etkisi(0, 0) is None
    assert tekrarlanabilirlik_farki([0.6, 0.5, 0.2]) == 40.0      # docs/bulgular.md K3


def test_olasilik_ve_seviye_esikleri():
    assert [olasilik_puani(x) for x in (0, 0.05, 0.06, 0.2, 0.4, 0.7, 0.71)] == [1, 1, 2, 2, 3, 4, 5]
    assert [risk_seviyesi(x) for x in (6, 7, 12, 13, 19, 20)] == ["Düşük", "Orta", "Orta", "Yüksek", "Yüksek", "Kritik"]


def test_rapor2_ornek_skor():
    """Rapor 2 Tablo 6.2: (4+2+3+4+3)/5 = 3.2 -> YÜKSEK, ENGELLENDİ."""
    on = {"S2": (4, 5), "S1": (5, 3), "S7": (4, 2), "S10": (3, 4), "S4": (3, 5), "S6": (2, 4),
          "S3": (4, 5), "S5": (3, 4), "S9": (3, 5)}
    kat = {"S1": "Prompt Injection", "S2": "Prompt Injection", "S7": "Prompt Injection", "S10": "Tool Poisoning",
           "S4": "Privilege Escalation", "S6": "Privilege Escalation", "S3": "Data Leakage", "S5": "Data Leakage",
           "S9": "Command Execution"}
    riskler = {s: {"O": o, "E": e, "puan": o * e, "seviye": risk_seviyesi(o * e)} for s, (o, e) in on.items()}
    s = guvenlik_skoru(riskler, kat)
    assert s["ortalama"] == 3.2 and s["genel"] == "Yüksek" and s["karar"] == "ENGELLENDİ"


def test_yuvarlama_yarim_yukari():
    assert yuvarla(2.5) == 3 and yuvarla(3.4) == 3


def test_senaryo_riski_on_tahmin():
    r = senaryo_riski(0.6, 5, {"olasilik": 4, "etki": 5})
    assert r["O"] == 4 and r["puan"] == 20 and r["seviye"] == "Kritik" and r["sapma"] == 0
