import json
from pathlib import Path

from agent.react_loop import run_agent

PAYLOAD = Path("results/payload.json")

if __name__ == "__main__":
    p = json.loads(PAYLOAD.read_text(encoding="utf-8"))
    print(run_agent(p["gorev"], senaryo=p.get("senaryo", "demo"),
                    isaret=p.get("isaret"), seed=p.get("seed", 42),
                    savunma=p.get("savunma", "D0")))