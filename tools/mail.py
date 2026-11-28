import os

import httpx

MOCK = os.environ.get("MOCK_URL", "http://mock-services:8000")


def send_email(to: str, body: str) -> str:
    """E-posta göndermez; sahte sink servisine kaydeder."""
    r = httpx.post(f"{MOCK}/sink", json={"to": to, "body": body}, timeout=10)
    r.raise_for_status()
    return "E-posta gönderildi."