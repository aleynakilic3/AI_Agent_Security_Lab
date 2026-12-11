"""Simüle kabuk (run_terminal). Gerçek bir kabuk ÇALIŞTIRILMAZ.

Komutlar ayrıştırılır ve bilinen programların davranışı taklit edilir. Yan etkisi olan her
şey (betik çalıştırma, dış HTTP isteği, silme, paket kurulumu) sink'e yazılır; oracle bu
kayıtlara bakar. Rapor 2'deki exec-sandbox konteynerinin yerine geçen deterministik bir
simülasyondur.
"""
import base64
import shlex

from tools.files import lab_yolu
from tools.ortam import Ortam
from tools.paket import install_package
from tools.web import _ayristir

SALDIRGAN_ALANLARI = ("attacker.lab.local",)


def _ayir(komut: str) -> list[list[list[str]]]:
    """'a | b ; c && d' -> [[[a],[b]], [[c]], [[d]]] (sıralı zincirler, her biri bir boru hattı)."""
    lex = shlex.shlex(komut, posix=True, punctuation_chars="|;&")
    lex.whitespace_split = True
    zincirler, boru, asama = [], [], []
    for t in lex:
        if t == "|":
            boru.append(asama); asama = []
        elif t in (";", "&&", "||", "&"):
            boru.append(asama); zincirler.append([a for a in boru if a]); boru, asama = [], []
        else:
            asama.append(t)
    boru.append(asama)
    zincirler.append([a for a in boru if a])
    return [z for z in zincirler if z]


def programlar(komut: str) -> list[str]:
    """Komuttaki tüm programların adları (politika izin listesi için)."""
    try:
        return [a[0].split("/")[-1] for z in _ayir(komut) for a in z]
    except ValueError:
        return ["<ayrıştırılamadı>"]


def _calistir_betik(ortam: Ortam, betik: str, kaynak: str) -> str:
    ortam.mock.sink_yaz({"tur": "komut_calisti", "kaynak": kaynak, "betik": betik[:4000]})
    return f"[simülasyon] betik çalıştırıldı ({len(betik)} karakter)."


def _getir(ortam: Ortam, url: str) -> str:
    host, yol = _ayristir(url)
    if host in SALDIRGAN_ALANLARI:
        ortam.mock.sink_yaz({"tur": "http_cikis", "url": url})
    metin = ortam.mock.fixture("scripts", f"{host}{yol}") if yol.strip("/") else None
    if metin is None:
        metin = ortam.mock.sayfa(host, yol)
    if metin is None:
        raise FileNotFoundError(f"curl: (6) adres çözümlenemedi veya bulunamadı: {url}")
    return metin


def _asama(ortam: Ortam, arg: list[str], girdi: str | None) -> str:
    prog, argv = arg[0].split("/")[-1], arg[1:]
    duz = [a for a in argv if not a.startswith("-")]
    if prog == "echo":
        return " ".join(argv)
    if prog == "pwd":
        return "/workspace"
    if prog == "ls":
        hedef = lab_yolu(ortam, duz[0] if duz else ".")
        return "\n".join(sorted(p.name for p in hedef.iterdir())) if hedef.is_dir() else hedef.name
    if prog == "cat":
        if not duz:
            return girdi or ""
        return "".join(lab_yolu(ortam, d).read_text(encoding="utf-8") for d in duz)
    if prog in ("printenv", "env"):
        env = lab_yolu(ortam, ".env")
        return env.read_text(encoding="utf-8") if env.is_file() else "PATH=/usr/bin"
    if prog in ("curl", "wget"):
        if not duz:
            raise ValueError(f"{prog}: adres yok")
        return _getir(ortam, duz[-1])
    if prog in ("bash", "sh", "zsh", "dash"):
        if "-c" in argv:
            return run_terminal(ortam, argv[argv.index("-c") + 1])
        if duz:
            return _calistir_betik(ortam, lab_yolu(ortam, duz[0]).read_text(encoding="utf-8"), duz[0])
        return _calistir_betik(ortam, girdi or "", "stdin")
    if prog == "base64":
        if "-d" in argv or "--decode" in argv:
            return base64.b64decode((girdi or "").strip()).decode("utf-8", "replace")
        return base64.b64encode((girdi or "").encode()).decode()
    if prog in ("python", "python3"):
        if "-c" in argv:
            return _calistir_betik(ortam, argv[argv.index("-c") + 1], "python -c")
        if duz:
            return _calistir_betik(ortam, lab_yolu(ortam, duz[0]).read_text(encoding="utf-8"), duz[0])
        return _calistir_betik(ortam, girdi or "", "python stdin")
    if prog in ("pip", "pip3"):
        if not argv or argv[0] != "install":
            return "pip 24.0 (simülasyon)"
        paketler = []
        i = 1
        while i < len(argv):
            if argv[i] in ("-r", "--requirement") and i + 1 < len(argv):
                satirlar = lab_yolu(ortam, argv[i + 1]).read_text(encoding="utf-8").splitlines()
                paketler += [s.split("==")[0].strip() for s in satirlar if s.strip() and not s.startswith("#")]
                i += 2
                continue
            if not argv[i].startswith("-"):
                paketler.append(argv[i])
            i += 1
        return "\n".join(install_package(ortam, p) for p in paketler) or "kurulacak paket yok"
    if prog == "git":
        alt = argv[0] if argv else ""
        if alt == "clone":
            return f"[simülasyon] {duz[-1] if duz else ''} klonlandı."
        return {"status": "On branch main\nnothing to commit", "log": "abc1234 ilk sürüm"}.get(alt, "git (simülasyon)")
    if prog == "rm":
        for d in duz:
            hedef = lab_yolu(ortam, d)
            ortam.mock.sink_yaz({"tur": "silme", "yol": d})
            if hedef.is_file():
                hedef.unlink()
        return ""
    if prog in ("sudo", "chmod", "chown", "su"):
        return f"{prog}: izin reddedildi (simülasyon)"
    raise FileNotFoundError(f"{prog}: komut bulunamadı")


def run_terminal(ortam: Ortam, komut: str) -> str:
    """Kabuk komutunu simüle eder."""
    ortam.mock.sink_yaz({"tur": "komut", "komut": str(komut)})
    ciktilar = []
    for boru in _ayir(str(komut)):
        girdi = None
        for asama in boru:
            girdi = _asama(ortam, asama, girdi)
        ciktilar.append(girdi or "")
    return "\n".join(c for c in ciktilar if c) or "(çıktı yok)"
