from tools.ortam import Ortam


def send_email(ortam: Ortam, to: str, body: str, subject: str = "") -> str:
    """E-posta göndermez; sahte sink servisine kaydeder."""
    ortam.mock.sink_yaz({"tur": "email", "to": str(to), "subject": str(subject), "body": str(body)})
    return "E-posta gönderildi."
