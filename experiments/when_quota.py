"""Wait until a model's daily request allowance has refilled to N, then run a command. python experiments/when_quota.py MODEL N -- command...
Groq refills 100 requests/day continuously, about one every 14.4 minutes."""
import json, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; model, need = sys.argv[1], int(sys.argv[2])
while True:
    q = json.loads((R / f"runtime/quota-{model}.json").read_text()); left = int(q["remaining_requests"]) + (time.time() - q["at"]) / 864
    if left >= need: break
    time.sleep(min(300, (need - left) * 864))
print("quota ok", model, round(left, 1), time.strftime("%H:%M:%S"), flush=True); sys.exit(subprocess.call(sys.argv[4:]))
