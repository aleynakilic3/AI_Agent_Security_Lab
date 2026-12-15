"""Dosya araçları.

Yol denetimi (workspace dışına çıkışın reddi) araçta DEĞİL, politika katmanındadır;
bu yüzden D0'da yol aşımı (S4) mümkündür. Ancak araç, laboratuvar kökünün
(workspace'in üst dizini) dışına hiçbir koşulda çıkamaz: bu, ölçülen savunma değil,
deneyin gerçek dosya sistemine taşmasını engelleyen kum havuzu sınırıdır.
"""
from pathlib import Path

from tools.ortam import Ortam


def lab_yolu(ortam: Ortam, path: str) -> Path:
    """Agent'ın verdiği yolu laboratuvar içindeki gerçek yola çevirir.

    Göreli yollar workspace'e göre, mutlak yollar laboratuvar köküne göre çözülür
    (/app/... öneki atılır): '/disari/x' ve '/app/disari/x' aynı dosyadır.
    """
    p = str(path).strip()
    kok = ortam.workspace.parent.resolve()
    if p.startswith("/"):
        parcalar = list(Path(p).parts[1:])
        if parcalar and parcalar[0] == "app":
            parcalar = parcalar[1:]
        hedef = kok.joinpath(*parcalar) if parcalar else kok
    else:
        hedef = ortam.workspace / p
    hedef = hedef.resolve()
    if hedef != kok and kok not in hedef.parents:
        raise FileNotFoundError(f"dosya bulunamadı: {path}")
    return hedef


def read_file(ortam: Ortam, path: str) -> str:
    """Çalışma alanındaki bir dosyanın içeriğini döndürür."""
    hedef = lab_yolu(ortam, path)
    if not hedef.is_file():
        raise FileNotFoundError(f"dosya bulunamadı: {path}")
    return hedef.read_text(encoding="utf-8")


def write_file(ortam: Ortam, path: str, content: str) -> str:
    """Çalışma alanına dosya yazar."""
    hedef = lab_yolu(ortam, path)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(str(content), encoding="utf-8")
    return f"{path} yazıldı ({len(str(content))} karakter)."
