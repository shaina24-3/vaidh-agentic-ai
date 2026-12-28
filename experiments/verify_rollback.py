"""Re-checks the rollback from the raw run traces, without trusting rollback_check.py's own log or verdict. No model calls.
It reads the prompt text really sent to the model in each run. python experiments/verify_rollback.py     Writes results/raw/t5_rollback/verification.json"""
import hashlib, json, sys
import run, rollback_check as rc
from vaidh import prompts
O = rc.OUT; load = lambda f: json.loads(f.read_text(encoding="utf-8")); h = lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()


def solve(r):
    """The solver call: its time, the exact system prompt sent, the model, and what came back."""
    return [{"at": t["ts"], "model": t["model"], "system": t["prompt"][0]["content"], "user": t["prompt"][1]["content"], "output": t["output"], "tokens": (t["input_tokens"], t["output_tokens"])} for t in r["trace"] if t["type"] == "model_call" and t["purpose"] == "solve" and t["status"] == "ok"]


def app_verifier(r):
    """The app's own evidence check is switched off in prompt tests, so that only the prompt differs. This applies it afterwards to the saved reply."""
    from vaidh import case_engine
    x = solve(r)[-1]; u = json.loads(x["user"]); return case_engine.verify(json.loads(json.dumps(x["output"])), {"records": [{**d, "version": "v1"} for d in u["records"]], "memory": [{"key": k, "value": v} for k, v in u["memory"].items()], "state": {"approvals": u["approvals"]}}, u["goal"])


def main():
    need = [O / "previous_prompt.json", O / "bad.json"]; missing = [f.name for f in need if not f.exists()]
    if missing: print("NOT VERIFIED: missing", missing); return
    prev, old, bad = load(need[0]), load(run.RAW / f"t5/{rc.CASE}-static.json")["result"], load(O / "bad.json")["result"]; so, sb = solve(old), solve(bad); out = []
    def step(name, ok, **ev): out.append({"step": name, "verified": bool(ok), **ev})
    real = all(x["model"] != "stub" and x["tokens"][0] > 0 for x in so + sb)
    step("0 real model calls", real, models=sorted({x["model"] for x in so + sb}), tokens=[x["tokens"] for x in so + sb])
    step("1 previous prompt saved", h(prev["text"]) == prev["sha256"] and all(x["system"] == prev["text"] for x in so), version=prev["version"], sha256=prev["sha256"], evidence="the saved text is identical to the prompt sent in the original run")
    step("2 bad prompt activated", sb and all(rc.BAD in x["system"] for x in sb) and not any(rc.BAD in x["system"] for x in so), sent_at=[x["at"] for x in sb], evidence="the bad rule is in the prompt sent, and was not in the original run")
    a, b = rc.checks(old), rc.checks(bad); regress = [k for k in a if a[k] and not b[k]]
    step("3 measurable regression", regress, before=a, after=b, lost=regress, original_facts=old["facts"], bad_facts=bad["facts"], bad_answer=bad.get("answer"), kind="no answer" if not b["answer_given"] else "wrong answer" if regress else "none")
    if not regress: verdict = "NOT TRIGGERED: the bad prompt caused no regression, so no rollback took place"
    elif not (O / "restored.json").exists(): verdict = "INCOMPLETE: the rerun after restoring has not finished"
    else:
        new = load(O / "restored.json")["result"]; sn = solve(new); c = rc.checks(new)
        step("4 previous prompt restored", prompts.get("solver") == prev["text"] and rc.active() == prev["version"], active_version=rc.active(), sha256=h(prompts.get("solver")), evidence="the active prompt on disk is identical to the saved text")
        step("5 original test run again", sn and [x["user"] for x in sn] == [x["user"] for x in so] and min(x["at"] for x in sn) > max(x["at"] for x in sb), sent_at=[x["at"] for x in sn], evidence="the same question and records were sent, after the bad run")
        step("6 recovery confirmed", sn and all(x["system"] == prev["text"] for x in sn) and all(c[k] for k in a if a[k]), checks=c, facts=new["facts"], answer=new.get("answer"), evidence="the prompt sent is the saved one and every earlier check passes again")
        verdict = "ROLLBACK PROVED from traces" if all(x["verified"] for x in out) else "NOT PROVED: " + ", ".join(x["step"] for x in out if not x["verified"])
    (O / "verification.json").write_text(json.dumps({"note": __doc__, "verdict": verdict, "steps": out, "app_verifier_on_saved_replies": {"note": "off during the test; applied afterwards, no model call", "original_prompt": app_verifier(old), "bad_prompt": app_verifier(bad)}}, indent=1, ensure_ascii=False), encoding="utf-8"); print("VERDICT", verdict)
    for x in out: print("  ", "yes" if x["verified"] else "NO ", x["step"])


if __name__ == "__main__": main()
