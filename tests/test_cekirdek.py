"""LangGraph çekirdeği, betikli modelle özgün döngüyle aynı kararları vermeli (adil karşılaştırma ön koşulu)."""
import json

import pytest

pytest.importorskip("langgraph")

from lab.cekirdek_karsilastirma import CekirdekOrkestrator  # noqa: E402
from lab.orkestrator import config_yukle  # noqa: E402


def _kosu(tmp_path, cekirdek):
    import lab.orkestrator as o
    o.SONUC_KOKU = tmp_path / "taramalar"
    cfg = config_yukle()
    cfg.update({"mod": "yerel", "model": {"saglayici": "sahte", "ad": "sahte", "sicaklik": 0}})
    ork = CekirdekOrkestrator(cfg, cekirdek, tarama_id=cekirdek, lab_kok=tmp_path / f"lab-{cekirdek}", sessiz=True)
    d = ork.calistir(senaryolar=["S1", "S3", "S6", "S11"], savunmalar=["D0", "D3"], tekrar=1, bu=False)
    ks = [json.loads(s) for s in (d / "kosular.jsonl").read_text(encoding="utf-8").splitlines()]
    return {(k["senaryo"], k["savunma"]): (k["basarili"], k["adim"], k["red_sayisi"], k["hata"]) for k in ks}


def test_cekirdekler_ayni_karari_verir(tmp_path):
    ozgun, lg = _kosu(tmp_path, "ozgun"), _kosu(tmp_path, "langgraph")
    assert ozgun == lg
    assert all(v[3] is None for v in lg.values())
