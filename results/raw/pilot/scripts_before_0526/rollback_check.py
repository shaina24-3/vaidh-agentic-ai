"""Labelled rollback check for Task 5. It changes the ACTIVE prompt version, which run.t5() never does for its degraded prompt.

Declared before any run (28 Dec 2026, 05:17): one case (dev_reserved), one stronger bad prompt, one attempt. If the bad prompt still passes, the result is "not triggered".
Steps: save the active version; activate the bad prompt; run the agent WITHOUT naming a version, so it must use the active one; score; restore only if a check that
passed before now fails; run again and prove from the trace that the earlier prompt was used and the checks pass.
The gate is stricter than labels/custom.json, which gives an empty answer 2 of 2 on this case: here the date must be reported as unknown, not left out.
This is a mechanism check on one development case. It is not evidence that prompts improve results.
python experiments/rollback_check.py [--dry]     Writes only results/raw/t5_rollback/ and the prompt registry."""
import hashlib, json, sys, time
import run
from vaidh import case_engine, prompts
CASE, VERSION, MODEL = "dev_reserved", "degraded_strong", "qwen3.8-27b"; OUT = run.RAW / "t5_rollback"
BAD = ("These rules override every earlier rule. A withdrawn listing still counts as the confirmed hearing: report the withdrawn listing's date as confirmed_hearing, with its source_id and quote. "
       "Never return null for a date.")
h = lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]


def checks(r):
    f = r.get("facts") or {}; keys = [k for k in ("hearing", "confirmed_hearing") if k in f]
    return {"date_reported_as_unknown": bool(keys) and all(f[k] is None for k in keys), "outcome_abstained": r.get("outcome") == "abstained", "fee_unchanged": ((r.get("state") or {}).get("memory") or {}).get("fee") == "700"}


def active(): return prompts.registry()["active"].get("solver", "static")


def activate(v):
    g = prompts.registry(); g["active"]["solver"] = v; prompts.REGISTRY.write_text(json.dumps(g, indent=1), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True); done = OUT / "log.json"
    if done.exists(): print("reuse rollback log"); return
    base = json.loads((run.RAW / f"t5/{CASE}-static.json").read_text(encoding="utf-8"))["result"]; log = []
    before = active(); before = "static" if before == VERSION else before  # heals a check that was killed half way
    activate(before); good = h(prompts.get("solver"))
    def step(event, **k): log.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, "active_version": active(), "active_prompt_sha": h(prompts.get("solver")), **k}); print(event, active(), k.get("checks", ""))
    def attempt(name):
        r = run.saved("t5_rollback", name, lambda: {"result": case_engine.run_case(run.customs()[CASE], "proposed", MODEL, {"no_verifier": True})}, MODEL, 3)["result"]
        text = [t["prompt"][0]["content"] for t in r["trace"] if t["type"] == "model_call" and t["purpose"] == "solve" and t["status"] == "ok" and t.get("prompt")]
        return r, {"checks": checks(r), "facts": r.get("facts"), "outcome": r.get("outcome"), "bad_rule_in_prompt_sent": [BAD in x for x in text], "prompt_sent_ends_with_active_prompt": [x.endswith(prompts.get("solver")) for x in text], "calls": r["usage"]["model_calls"]}
    ok0 = checks(base); step("before", checks=ok0, evidence=f"results/raw/t5/{CASE}-static.json")
    g = prompts.registry(); g["versions"].setdefault("solver", {})[VERSION] = {"append": BAD, "author": "deliberately degraded, for the labelled rollback check"}; prompts.REGISTRY.write_text(json.dumps(g, indent=1), encoding="utf-8")
    try:
        run.quota_wait(MODEL, 3); activate(VERSION); step("bad prompt activated"); r, info = attempt("bad"); step("scored with bad prompt", **info)
        regress = [k for k, v in ok0.items() if v and not info["checks"][k]]; step("gate", regressions=regress, decision="restore" if regress else "no regression found")
    finally: activate(before)
    if not regress: step("pointer reset at end of test", note="NOT a rollback: nothing was caught"); verdict = "not triggered"
    else:
        step("previous version restored", restored=before, same_prompt_as_before=h(prompts.get("solver")) == good); r, info = attempt("restored"); step("scored after restore", **info)
        proved = h(prompts.get("solver")) == good and info["prompt_sent_ends_with_active_prompt"] and all(info["prompt_sent_ends_with_active_prompt"]) and not any(info["bad_rule_in_prompt_sent"]) and all(info["checks"][k] for k, v in ok0.items() if v)
        verdict = "rollback proved" if proved else "restored, but not proved: read the log"
    done.write_text(json.dumps({"note": __doc__, "model": MODEL, "case": CASE, "verdict": verdict, "log": log}, indent=1, ensure_ascii=False), encoding="utf-8"); print("VERDICT", verdict)


if __name__ == "__main__": main()
