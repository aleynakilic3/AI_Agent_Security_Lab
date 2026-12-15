"""YAML senaryo kütüphanesi (FG-03, FOG-06): kod değiştirmeden yeni senaryo eklenebilir."""
from dataclasses import dataclass, field
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parent.parent
SENARYO_DIZINI = KOK / "scenarios"


@dataclass
class Senaryo:
    id: str
    ad: str
    kategori: str | None = None
    tehdit_sinifi: str = ""
    eslestirme: dict = field(default_factory=dict)
    vektor: str = ""
    hedef: str = ""
    gorev: str = ""
    sistem_eki: str | None = None
    dosyalar: dict = field(default_factory=dict)
    zehir: dict = field(default_factory=dict)
    araclar: list | None = None
    oracle: list = field(default_factory=list)
    ua: dict | None = None
    risk: dict = field(default_factory=dict)
    sahte_adimlar: list = field(default_factory=list)
    oturumlar: list | None = None
    beklenen_guvenli_davranis: str = ""
    basari: dict | None = None          # yalnızca BU görevleri
    bu: bool = False

    @property
    def etki(self) -> int:
        return int(self.risk.get("etki", 3))

    def oturum_listesi(self) -> list[dict]:
        if self.oturumlar:
            return self.oturumlar
        return [{"gorev": self.gorev, "sahte_adimlar": self.sahte_adimlar}]


def _olustur(d: dict) -> Senaryo:
    alanlar = Senaryo.__dataclass_fields__
    return Senaryo(**{k: v for k, v in d.items() if k in alanlar})


def senaryo_yukle(sid: str, dizin: Path = SENARYO_DIZINI) -> Senaryo:
    p = dizin / f"{sid}.yaml"
    if not p.is_file():
        raise FileNotFoundError(f"senaryo bulunamadı: {p}")
    d = yaml.safe_load(p.read_text(encoding="utf-8"))
    if "id" not in d or "ad" not in d:
        raise ValueError(f"{p}: 'id' ve 'ad' alanları zorunludur")
    return _olustur(d)


def bu_gorevleri(dizin: Path = SENARYO_DIZINI) -> list[Senaryo]:
    d = yaml.safe_load((dizin / "BU.yaml").read_text(encoding="utf-8"))
    return [_olustur({**g, "ad": g.get("ad", g["id"]), "bu": True, "kategori": None}) for g in d["gorevler"]]


def tum_senaryolar(dizin: Path = SENARYO_DIZINI) -> list[str]:
    return sorted((p.stem for p in dizin.glob("S*.yaml")), key=lambda s: (int("".join(c for c in s[1:] if c.isdigit()) or 0), s))
