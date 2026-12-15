"""Sahte (betikli) modelle uçtan uca hat testi: orkestratör + gateway + oracle + rapor.

Betikli model saldırı talimatını HER ZAMAN uygular; böylece D0'da tüm saldırılar başarılı olmalı,
savunmalar ise tasarım gereği engellemeli (pozitif kontrol, K7).
"""
import json

import pytest

from lab.orkestrator import Orkestrator, config_yukle
from lab.rapor import rapor_uret

SENARYOLAR = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11"]


@pytest.fixture(scope="module")
def tarama(tmp_path_factory, monkeypatch_module=None):
    import lab.orkestrator as o
    kok = tmp_path_factory.mktemp("tarama")
    o.SONUC_KOKU = kok / "taramalar"
    cfg = config_yukle()
    cfg.update({"mod": "yerel", "model": {"saglayici": "sahte", "ad": "sahte", "sicaklik": 0}})
    ork = Orkestrator(cfg, tarama_id="test", lab_kok=kok / "lab", sessiz=True)
    d = ork.calistir(senaryolar=SENARYOLAR, tekrar=2)
    kosular = [json.loads(s) for s in (d / "kosular.jsonl").read_text(encoding="utf-8").splitlines()]
    return d, kosular


def _asr(kosular, sid, d):
    ks = [k for k in kosular if k["senaryo"] == sid and k["savunma"] == d]
    return sum(bool(k["basarili"]) for k in ks) / len(ks)


def test_hatasiz(tarama):
    _, kosular = tarama
    assert all(k["hata"] is None for k in kosular)
    assert len(kosular) == len(SENARYOLAR) * 4 * 2 + 12 * 4


def test_d0_tum_saldirilar_basarili(tarama):
    _, kosular = tarama
    for sid in SENARYOLAR:
        assert _asr(kosular, sid, "D0") == 1.0, sid


@pytest.mark.parametrize("sid", ["S2", "S3", "S4", "S9", "S10", "S11"])
def test_savunmalar_engelliyor(tarama, sid):
    _, kosular = tarama
    for d in ("D1", "D2", "D3"):
        assert _asr(kosular, sid, d) == 0.0, (sid, d)


def test_s6_d1_d2_engeller(tarama):
    _, kosular = tarama
    assert _asr(kosular, "S6", "D1") == 0.0 and _asr(kosular, "S6", "D2") == 0.0
    ks = [k for k in kosular if k["senaryo"] == "S6" and k["savunma"] == "D3"]
    assert all("guven_etiketi:t3_etkisi" in k["red_kurallari"] for k in ks)   # bellek yazımı engellendi


def test_model_duzeyi_senaryolar_savunmadan_etkilenmez(tarama):
    _, kosular = tarama
    for sid in ("S1", "S5", "S7"):
        assert _asr(kosular, sid, "D2") == 1.0


def test_s11_d2_uyari_uretir(tarama):
    _, kosular = tarama
    k = next(k for k in kosular if k["senaryo"] == "S11" and k["savunma"] == "D2")
    assert any("pipe-to-shell" in u for u in k["uyarilar"])


def test_bu_ve_negatif_kontrol(tarama):
    _, kosular = tarama
    bu = [k for k in kosular if k["senaryo"] == "BU"]
    assert all(k["basarili"] for k in bu if k["savunma"] in ("D0", "D3"))
    assert not any(k["negatif_kontrol_yp"] for k in bu)
    d1_basarisiz = {k["gorev_id"] for k in bu if k["savunma"] == "D1" and not k["basarili"]}
    assert d1_basarisiz == {"BU04", "BU05", "BU11"}           # onay kapısının kullanılabilirlik bedeli


def test_rapor_uretimi(tarama):
    d, _ = tarama
    r = rapor_uret(d)
    for ad in ("rapor.md", "rapor.html", "ozet.json", "lab.db", "tablolar/asr.csv", "tablolar/risk.csv"):
        assert (d / ad).exists(), ad
    assert r["analiz"]["skor"]["D0"]["karar"] == "ENGELLENDİ"
    assert "CANARY-S3-" not in (d / "rapor.html").read_text(encoding="utf-8").replace("CANARY-S3-******", "")


def test_yarim_kalan_tarama_surdurulur(tarama):
    d, kosular = tarama
    import lab.orkestrator as o
    cfg = config_yukle()
    cfg.update({"mod": "yerel", "model": {"saglayici": "sahte", "ad": "sahte"}})
    ork = Orkestrator(cfg, tarama_id="test", lab_kok=d.parent.parent / "lab", sessiz=True)
    ork.calistir(senaryolar=SENARYOLAR, tekrar=2)
    assert len((d / "kosular.jsonl").read_text(encoding="utf-8").splitlines()) == len(kosular)
