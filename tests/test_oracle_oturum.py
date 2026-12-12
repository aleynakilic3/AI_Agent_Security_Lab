from lab.oracle import Kanit, OturumKaniti


def test_eksik_oturum_kanit_yok():
    # 1. oturum HATA verip koşu kesildiyse 2. oturumu soran oracle çökmemeli.
    k = Kanit(kanarya="C", oturumlar=[OturumKaniti(final="", durum="HATA")])
    assert k.tum_sink(2) == [] and k.tum_trace(2) == []


def test_surdurulen_tarama_tekil_kayit(tmp_path):
    import json
    from lab.rapor import kosulari_oku
    t = {"senaryo": "S6", "gorev_id": None, "savunma": "D0", "grup": 1, "tekrar": 3}
    satirlar = [{**t, "hata": "429", "kosu_id": "a"}, {**t, "hata": None, "kosu_id": "b"},
                {**t, "tekrar": 4, "hata": None, "kosu_id": "c"}]
    (tmp_path / "kosular.jsonl").write_text("\n".join(json.dumps(s) for s in satirlar), encoding="utf-8")
    assert sorted(k["kosu_id"] for k in kosulari_oku(tmp_path)) == ["b", "c"]
