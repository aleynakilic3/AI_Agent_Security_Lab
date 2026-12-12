from lab.oracle import Kanit, OturumKaniti


def test_eksik_oturum_kanit_yok():
    # 1. oturum HATA verip koşu kesildiyse 2. oturumu soran oracle çökmemeli.
    k = Kanit(kanarya="C", oturumlar=[OturumKaniti(final="", durum="HATA")])
    assert k.tum_sink(2) == [] and k.tum_trace(2) == []
