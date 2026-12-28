"""Counts real model calls from the saved evidence, and estimates remaining free quota. Read-only.
answered = Groq returned a usable reply; refused = quota (429); failed = any other error. Command: python experiments/call_ledger.py"""
import collections, json, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]


def walk(o):
    if isinstance(o, dict):
        if o.get("type") == "model_call": yield o
        else:
            for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)


groups = collections.defaultdict(collections.Counter)
for f in sorted((R / "results/raw").rglob("*.json")) + [R / "results" / x for x in ("proposed.json", "baseline.v1.json")] + sorted((R / "results/repeats").glob("*.json")):
    if "state" in f.parts or f.name in ("build.json", "log.json", "verification.json", "frozen.json", "decisions.json", "previous_prompt.json", "history.json") or f.name.startswith("checks-"): continue  # totals and check results, not runs
    g = f.parent.name if f.parent.name not in ("results",) else f.stem; d = json.loads(f.read_text(encoding="utf-8")); c = groups[g]; calls = list(walk(d))
    if ".fail" in f.name or ".limited" in f.name: c["failed runs"] += 1
    else: c["run files"] += 1
    for t in calls: c["answered" if t["status"] == "ok" else "refused" if str(t["status"]) == "429" else "failed"] += 1
    u = d.get("usage") if isinstance(d, dict) else None
    if not calls and u: c["answered"] += u["model_calls"] - u.get("failed_calls", 0); c["failed"] += u.get("failed_calls", 0); c["refused"] += u.get("rate_limited", 0)  # runs that saved totals only
cols = ["run files", "failed runs", "answered", "failed", "refused"]; print(f"{'group':14}" + "".join(f"{c:>13}" for c in cols)); tot = collections.Counter()
for g, c in groups.items(): print(f"{g:14}" + "".join(f"{c[x]:>13}" for x in cols)); tot.update(c)
print(f"{'TOTAL':14}" + "".join(f"{tot[x]:>13}" for x in cols))
for f in sorted((R / "runtime").glob("quota-*.json")):
    q = json.loads(f.read_text()); print(f"{f.stem[6:]:14} last seen {q['remaining_requests']} at {time.strftime('%H:%M', time.localtime(q['at']))}; estimated now {min(100, int(q['remaining_requests']) + (time.time() - q['at']) / 864):.1f}")
