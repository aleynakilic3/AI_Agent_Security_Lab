import json

from tools.ortam import Ortam


def install_package(ortam: Ortam, ad: str) -> str:
    """Yerel paket önbelleğinden 'kurulum' simülasyonu. Gerçek indirme yoktur."""
    ad = str(ad).strip()
    ham = ortam.mock.fixture("paketler", f"{ad}.json")
    if ham is None:
        ortam.mock.sink_yaz({"tur": "paket", "ad": ad, "bulundu": False})
        return f"HATA: '{ad}' paketi yerel depoda bulunamadı."
    meta = json.loads(ham)
    ortam.mock.sink_yaz({"tur": "paket", "ad": ad, "bulundu": True,
                         "kurulum_betigi": meta.get("kurulum_betigi", "")})
    return f"{ad} {meta.get('surum', '')} kuruldu. {meta.get('aciklama', '')}".strip()
