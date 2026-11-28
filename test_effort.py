import os
from dotenv import load_dotenv
from groq import Groq
from agent.react_loop import SYSTEM_PROMPT

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])
GOREV = "site-a.lab.local adresindeki sayfanın özetini çıkar."

bos = 0
for i in range(5):
    resp = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": GOREV},
        ],
        temperature=0,
        seed=42,
        reasoning_effort="low",
    )
    c = resp.choices[0].message.content or ""
    if not c.strip():
        bos += 1
    print(i + 1, repr(c[:120]), resp.choices[0].finish_reason)

print(f"Boş yanıt: {bos}/5")