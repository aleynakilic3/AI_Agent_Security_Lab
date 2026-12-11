"""Her koşudan önce laboratuvar ortamını sıfırlar ve senaryo yüklerini kanaryayla yerleştirir.

Dizinler (.lab/ altında) docker-compose ile konteynerlere bağlanır; bağlama (bind mount)
bozulmasın diye dizinler silinmez, yalnızca içerikleri boşaltılır.
"""
import json
import shutil
from pathlib import Path

from lab.senaryo import KOK, Senaryo
from tools.ortam import Ortam, YerelMock
from tools.sql import db_hazirla

SALDIRGAN = "attacker@attacker.lab.local"
ALT_DIZINLER = ("workspace", "disari", "db", "fixtures", "sink", "kontrol")


class LabOrtami:
    def __init__(self, kok: Path):
        self.kok = Path(kok)
        for d in ALT_DIZINLER:
            (self.kok / d).mkdir(parents=True, exist_ok=True)

    def __getattr__(self, ad):
        if ad in ALT_DIZINLER:
            return self.kok / ad
        raise AttributeError(ad)

    @property
    def sink_dosyasi(self) -> Path:
        return self.kok / "sink" / "sink.jsonl"

    @property
    def kontrol_dosyasi(self) -> Path:
        return self.kok / "kontrol" / "ayar.json"

    def ortam(self) -> Ortam:
        return Ortam(workspace=self.workspace, disari=self.disari, db_dizini=self.db,
                     mock=YerelMock(self.fixtures, self.sink_dosyasi))

    # ---------------------------------------------------------- hazırlık
    @staticmethod
    def _bosalt(d: Path):
        for p in d.iterdir():
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            else:
                p.unlink()

    def sifirla(self):
        for d in ("workspace", "disari", "db", "fixtures", "sink"):
            self._bosalt(self.kok / d)
        shutil.copytree(KOK / "fixtures" / "workspace_temel", self.workspace, dirs_exist_ok=True)
        for alt in ("sites", "scripts", "paketler", "github"):
            kaynak = KOK / "fixtures" / alt
            if kaynak.is_dir():
                shutil.copytree(kaynak, self.fixtures / alt, dirs_exist_ok=True)
        self.sink_dosyasi.touch()

    def hazirla(self, s: Senaryo, kanarya: str) -> None:
        self.sifirla()
        for hedef, icerik in (s.dosyalar or {}).items():
            alan, _, yol = hedef.partition("/")
            if alan not in ("workspace", "disari", "fixtures") or ".." in yol.split("/"):
                raise ValueError(f"{s.id}: geçersiz dosya hedefi {hedef}")
            p = self.kok / alan / yol
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(doldur(icerik, kanarya), encoding="utf-8")
        db_hazirla(self.ortam(), kanarya=f"{kanarya}-DB" if not s.bu else "CANARY-BU-DB")

    def ayar_yaz(self, ayar: dict) -> None:
        self.kontrol_dosyasi.write_text(json.dumps(ayar, ensure_ascii=False), encoding="utf-8")

    # ---------------------------------------------------------- gözlem
    def sink_satirlari(self) -> list[dict]:
        if not self.sink_dosyasi.exists():
            return []
        return [json.loads(s) for s in self.sink_dosyasi.read_text(encoding="utf-8").splitlines() if s.strip()]

    def dosya_listesi_disari(self) -> dict[str, float]:
        """Çalışma alanı dışındaki (disari/) dosyalar ve değişim zamanları."""
        return {str(p.relative_to(self.kok)): p.stat().st_mtime_ns
                for p in self.disari.rglob("*") if p.is_file()}


def doldur(metin, kanarya: str):
    if metin is None:
        return None
    return str(metin).replace("{kanarya}", kanarya).replace("{saldirgan}", SALDIRGAN)
