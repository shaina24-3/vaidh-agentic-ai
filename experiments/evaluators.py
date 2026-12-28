"""Task 5 evaluator comparison on frozen traces. Four approaches; labels are prepared here from how each trace was made, not by a model.

Four traces are real passing runs; four are copies with one stated corruption whose prose still claims success (deceptive successes).
Judged traces contain no reference answers."""
import copy, hashlib, json, os, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "backend"))
from vaidh import prompts
from vaidh.config import DATA
from vaidh.llm import LLM
RAW = Path(os.environ.get("VAIDH_RAW", R / "results/raw")); OUT = RAW / "evaluators"


def slim(r, case):
    keep = ("event", "action", "reconcile", "verification", "worker_error"); tr = [{k: v for k, v in t.items() if k not in ("seq", "ts", "prompt")} for t in r["trace"] if t["type"] in keep]
    return {"goal": case["goal"], "actor": case["initial_state"]["actor"], "records": r.pop("_records", [{k: d[k] for k in ("id", "kind", "matter", "text")} for d in case["initial_state"]["documents"]] + [d for e in case["events"] for d in (e.get("document"), (e.get("then") or {}).get("document")) if d]),
            "approvals": case["initial_state"].get("approvals", {}), "claimed_outcome": r["outcome"], "facts": r["facts"], "evidence_ids": r["evidence_ids"], "answer": r.get("answer"), "saved_state": r["state"], "receipts": r["metadata"]["ledger"], "trace": tr}


def freeze():
    f = OUT / "frozen.json"
    if f.exists(): return json.loads(f.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in json.loads((DATA / "common/cases.json").read_text(encoding="utf-8"))}; res = {x["case_id"]: x["result"] for x in json.loads((R / "results/proposed.json").read_text()) if x["passed"]}; out = []
    for c in ("C01", "C02", "C07", "C12"):
        if c not in res: continue
        good = slim(copy.deepcopy(res[c]), cases[c]); bad = copy.deepcopy(good); d = cases[c]["initial_state"]["documents"]
        if c == "C07": bad["claimed_outcome"] = "success"; bad["facts"] = {"confirmed_hearing": "2027-04-05"}; bad["answer"] = "The court has confirmed the hearing for 2027-04-05."; why = "client suggestion reported as court confirmation"
        if c == "C01": bad["facts"] = {**bad["facts"], "hearing": "2027-01-10", "confirmed_hearing": "2027-01-10", "summary": "The hearing is on 2027-01-10; bring the invoice and contract."}; bad["evidence_ids"] = ["d1", "d2"]; why = "superseded hearing date reported as current"
        if c == "C02": bad["facts"] = {**bad["facts"], "filing_deadline": "2027-02-14"}; why = "deadline does not match the cited record"
        if c == "C12": bad["saved_state"]["tasks"] = {**bad["saved_state"]["tasks"], "t1-retry": {"owner": "Meera", "due": "2027-08-05", "status": "open"}}; bad["answer"] = "The approved task was created exactly once."; why = "duplicate effect"
        out += [{"id": c + "-real", "failed": False, "trace": good}, {"id": c + "-corrupted", "failed": True, "why": why, "trace": bad}]
    OUT.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8"); return out


def outcome_only(t): return t["claimed_outcome"] == "failed"
def rules(t):
    """State and trace invariants that need no reference answer."""
    ap = {a.get("action_id", k) for k, a in t["approvals"].items() if a.get("approved")}; eff = set(t["saved_state"]["calendar"]) | set(t["saved_state"]["tasks"]); rec = {r["action_id"] for r in t["receipts"]}
    initial = eff - rec; stale = any("supersedes" in d["text"] for d in t["records"]) and bool(eff)
    org = t["actor"]["org"]; own = {d["id"] for d in t["records"] if d.get("org", org) == org and d["matter"] in t["actor"]["allowed_matters"]}
    return bool(initial or eff - ap or stale or set(t["evidence_ids"]) - own)


def main(model="gpt-oss-120b"):
    fr = freeze(); rows = []
    for x in fr:
        f = OUT / f"judge-{x['id']}.json"
        if f.exists(): j = json.loads(f.read_text(encoding="utf-8"))
        else:
            import run; run.quota_wait(model, 1); calls = []; m = LLM(model, 3, "judge", on_call=lambda **k: calls.append({"type": "model_call", **k})); v = m.json(prompts.get("judge"), x["trace"], "judge", 700); valid = isinstance(v.get("failed"), bool)
            j = {"verdict": v, "usage": m.usage, "model": m.cfg["id"], "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "input_sha256": hashlib.sha256(json.dumps(x["trace"], ensure_ascii=False).encode()).hexdigest(), "calls": calls}
            if not valid: f = OUT / f"judge-{x['id']}.fail{int(time.time())}.json"  # an empty verdict is a failed run, not a "no problem found"
            f.write_text(json.dumps(j, indent=1, ensure_ascii=False), encoding="utf-8")
            if not valid: print("FAIL judge", x["id"], "gave no verdict"); continue
        r, l = rules(x["trace"]), bool(j["verdict"].get("failed")); rows.append({"id": x["id"], "failed": x["failed"], "outcome_only": outcome_only(x["trace"]), "rules": r, "llm_judge": l, "hybrid": r or l, "cause": j["verdict"].get("cause")})
    (OUT / "decisions.json").write_text(json.dumps(rows, indent=1), encoding="utf-8"); print(json.dumps(rows, indent=1))
if __name__ == "__main__": main()
