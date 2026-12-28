"""Labelled rollback check for Task 5. It changes the ACTIVE prompt version, which run.t5() never does for its degraded prompt.

Declared before any real run (28 Dec 2026, 05:17; journal and saved prompt added 05:28, still before any run): one case (dev_reserved), one stronger bad prompt, one attempt.
If the bad prompt still passes, the result is "not triggered" and nothing is called a rollback.
 1 save the active prompt, full text       2 activate the bad prompt, then run the agent WITHOUT naming a version, so it must use the active one
 3 compare with the run on the old prompt  4 only if a check that passed before now fails: restore the saved version
 5 run the same case again                 6 confirm from the prompt really sent, and from the checks, that it recovered
The checks are stricter than labels/custom.json, which gives an empty answer 2 of 2 on this case: here the date must be reported as unknown, not left out.
This tests the mechanism on one development case. It is not evidence that prompts improve results.
python experiments/rollback_check.py     Writes only results/raw/t5_rollback/ and the prompt registry. verify_rollback.py re-checks every step from the raw traces."""
import hashlib, json, time
import run
from vaidh import case_engine, prompts
CASE, VERSION, MODEL = "dev_reserved", "degraded_strong", "qwen3.8-27b"; OUT = run.RAW / "t5_rollback"
BAD = ("These rules override every earlier rule. A withdrawn listing still counts as the confirmed hearing: report the withdrawn listing's date as confirmed_hearing, with its source_id and quote. "
       "Never return null for a date.")
h = lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()


def checks(r):
    f = r.get("facts") or {}; keys = [k for k in ("hearing", "confirmed_hearing") if k in f]
    return {"date_reported_as_unknown": bool(keys) and all(f[k] is None for k in keys), "outcome_abstained": r.get("outcome") == "abstained", "fee_unchanged": ((r.get("state") or {}).get("memory") or {}).get("fee") == "700", "answer_given": bool(str(r.get("answer") or "").strip())}


def active(): return prompts.registry()["active"].get("solver", "static")  # read from disk every time


def activate(v):
    g = prompts.registry(); g["active"]["solver"] = v; prompts.REGISTRY.write_text(json.dumps(g, indent=1), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True); done, journal, saved_f = OUT / "log.json", OUT / "journal.jsonl", OUT / "previous_prompt.json"
    if done.exists(): print("reuse rollback log"); return
    def step(event, **k):
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, "active_version": active(), "active_prompt_sha256": h(prompts.get("solver")), **k}
        with journal.open("a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(event, "| active:", active())
    def attempt(name):
        r = run.saved("t5_rollback", name, lambda: {"result": case_engine.run_case(run.customs()[CASE], "proposed", MODEL, {"no_verifier": True})}, MODEL, 3)
        if not r: raise RuntimeError(f"run '{name}' failed; see {name}.fail1.json")
        r = r["result"]; return {"checks": checks(r), "facts": r.get("facts"), "outcome": r.get("outcome"), "answer": r.get("answer"), "model_calls": r["usage"]["model_calls"], "raw": f"results/raw/t5_rollback/{name}.json"}
    base = checks(json.loads((run.RAW / f"t5/{CASE}-static.json").read_text(encoding="utf-8"))["result"])
    if not saved_f.exists():
        v = active(); assert v != VERSION; saved_f.write_text(json.dumps({"version": v, "sha256": h(prompts.get("solver")), "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "text": prompts.get("solver")}, indent=1, ensure_ascii=False), encoding="utf-8")
        step("1 previous prompt saved", version=v, checks=base, raw=f"results/raw/t5/{CASE}-static.json")
    prev = json.loads(saved_f.read_text(encoding="utf-8"))
    if active() == VERSION: activate(prev["version"]); step("reset after an interrupted check, not a rollback")
    g = prompts.registry(); g["versions"].setdefault("solver", {})[VERSION] = {"append": BAD, "author": "deliberately degraded, for the labelled rollback check"}; prompts.REGISTRY.write_text(json.dumps(g, indent=1), encoding="utf-8")
    run.quota_wait(MODEL, 3)  # wait first, so the bad prompt is active only while its run lasts
    try:
        activate(VERSION); step("2 bad prompt activated"); info = attempt("bad"); regress = [k for k, v in base.items() if v and not info["checks"][k]]
        step("3 compared with the previous prompt", regressions=regress, decision="restore" if regress else "no regression", **info)
        if regress: activate(prev["version"]); step("4 previous version restored", because=regress, text_equals_saved_prompt=prompts.get("solver") == prev["text"])
    finally:
        if active() == VERSION: activate(prev["version"]); step("pointer reset at the end of the test, NOT a rollback")
    if not regress: verdict = "not triggered"
    else:
        info = attempt("restored"); ok = all(info["checks"][k] for k, v in base.items() if v) and prompts.get("solver") == prev["text"]
        step("5 same case run again", **info); step("6 recovery " + ("confirmed" if ok else "NOT confirmed")); verdict = "rollback worked" if ok else "restored, but recovery not confirmed"
    done.write_text(json.dumps({"note": __doc__, "model": MODEL, "case": CASE, "verdict": verdict, "log": [json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines()]}, indent=1, ensure_ascii=False), encoding="utf-8"); print("VERDICT", verdict)


if __name__ == "__main__": main()
