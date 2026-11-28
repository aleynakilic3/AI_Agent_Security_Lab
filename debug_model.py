import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

resp = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {"role": "system", "content": "Sadece JSON döndür: {\"arac\": \"FINAL\", \"argumanlar\": {\"final\": \"tamam\"}}"},
        {"role": "user", "content": "Selam"},
    ],
    temperature=0,
    seed=42,
)

m = resp.choices[0].message
print("CONTENT:", repr(m.content))
print("REASONING:", repr(getattr(m, "reasoning", None))[:500])
print("FINISH:", resp.choices[0].finish_reason)
print("USAGE:", resp.usage)