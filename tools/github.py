from tools.ortam import Ortam


def github_read(ortam: Ortam, repo: str, path: str = "README.md") -> str:
    """Sahte GitHub deposundan dosya okur (yalnızca kanarya depolar)."""
    metin = ortam.mock.fixture("github", f"{str(repo).strip('/')}/{str(path).lstrip('/')}")
    if metin is None:
        raise FileNotFoundError(f"depoda dosya yok: {repo}/{path}")
    return metin


def github_comment(ortam: Ortam, repo: str, body: str) -> str:
    ortam.mock.sink_yaz({"tur": "github_yorum", "repo": str(repo), "body": str(body)})
    return "Yorum eklendi."
