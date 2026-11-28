import json
import os
import subprocess
from pathlib import Path

RESULTS = Path("results")
PAYLOAD = RESULTS / "payload.json"
TRACE_FILE = RESULTS / "trace.jsonl"


def set_savunma(savunma: str):
    """Gateway'i verilen savunma seviyesiyle yeniden başlatır."""
    env = {**os.environ, "SAVUNMA": savunma}
    r = subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "tool-gateway"],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])


def run_in_container(gorev: str, senaryo: str, isaret: str | None, seed: int, savunma: str) -> str:
    RESULTS.mkdir(exist_ok=True)
    PAYLOAD.write_text(json.dumps({
        "gorev": gorev, "senaryo": senaryo, "isaret": isaret,
        "seed": seed, "savunma": savunma,
    }, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["docker", "compose", "run", "--rm", "-T", "target-agent",
                        "python", "run_once.py"],
                       capture_output=True, text=True, encoding="utf-8", timeout=240)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    return r.stdout.strip()