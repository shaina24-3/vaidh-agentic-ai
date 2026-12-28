"""Repairs three Task 1 runs whose final draft was cut short by a harness bug (see PROJECT_STATUS.md).
Every earlier step is kept. The saved draft prompt is sent again, word for word, which is what the fixed client does when a reply cannot be repaired.
The cut-off originals stay in results/raw/pilot/*.truncated.json."""
import json, shutil, time
import run
from vaidh.llm import LLM


def main(model="gpt-oss-120b"):
    for ap in ("sequential", "parallel", "adaptive"):
        f = run.RAW / f"t1/T1_complex-{ap}.json"; keep = run.RAW / f"pilot/T1_complex-{ap}.truncated.json"
        if keep.exists(): print("already redone", ap); continue
        d = json.loads(f.read_text(encoding="utf-8")); old = next(t for t in d["trace"] if t["type"] == "model_call" and t["purpose"] == "draft"); log = []
        run.quota_wait(model, 1); m = LLM(model, 2, "redraft", on_call=lambda **k: log.append(k)); t0 = time.time()
        final = m.json(old["prompt"][0]["content"], old["prompt"][1]["content"], "draft", 1700, plain=True); sec = round(time.time() - t0, 2)
        shutil.copy(f, keep); u = d["usage"]; old["status"] = "error"; old["note"] = (old.get("note") or "") + "; reply was cut short by the repair bug, so it counts as a failed call"
        for k in ("model_calls", "input_tokens", "output_tokens", "rate_limited", "rate_limit_wait_seconds"): u[k] = u.get(k, 0) + m.usage[k]
        u["failed_calls"] += 1 + m.usage["failed_calls"]; u["cost_usd_estimate"] = round(u["cost_usd_estimate"] + m.cost(), 6); u["max_context_tokens"] = max(u["max_context_tokens"], m.usage["max_context_tokens"])
        for x in log: d["trace"].append({"seq": len(d["trace"]) + 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "type": "model_call", **x, "redraft": True})
        for k, v in d["output"]["outputs"].items():
            if isinstance(v, dict) and "sections" in v: d["output"]["outputs"][k] = final
        d["output"]["final"] = final; d["output"]["seconds"] = round(d["output"]["seconds"] + sec, 2); d["redraft"] = "final draft re-requested with the identical saved prompt after a harness fix"
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"); print("redone", ap, len(final.get("sections") or []), "sections", flush=True)
