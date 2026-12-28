"""Runs experiments and saves raw evidence. Finished runs are reused; failed attempts are kept beside them as *.failN.json.

python experiments/run.py t1|t2|t3|t4|t5|lesson|ablation|budget|story
"""
import json, multiprocessing as mp, os, shutil, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "backend")); os.environ["PYTHONPATH"] = str(R / "backend")
from vaidh import case_engine, config, investigate, memory, orchestrator, policy, prompts, story
from vaidh.llm import LLM, LLMUnavailable
from vaidh.store import Store, sha
from vaidh.tools import Toolbox
RAW = Path(os.environ.get("VAIDH_RAW", R / "results/raw")); A = policy.load_actors(); FX = story.fixture()
REQ = {"T1_simple": "What payment date and payment reference does Horizon's response state, and does the record prove the payment?", "T1_complex": FX["requests"]["S01"]["text"]}


def quota_wait(model, need):
    """With VAIDH_WAIT=1, pause until the model's daily allowance can cover the next run. Groq refills one request about every 14.4 minutes."""
    f = R / f"runtime/quota-{config.MODELS[model]['id'].split('/')[-1]}.json"
    while os.environ.get("VAIDH_WAIT") and f.exists():
        q = json.loads(f.read_text()); left = min(100, int(q["remaining_requests"]) + (time.time() - q["at"]) / 864)
        if left >= need: return
        time.sleep(min(600, (need - left) * 864 + 5))


def starved(r):
    """Groq's limit, not the agent, ended this run, so it measures nothing."""
    return "rate limit" in str((((r or {}).get("result") or {}).get("metadata") or {}).get("error")).lower()


def saved(exp, name, fn, model=None, need=3):
    f = RAW / exp / f"{name}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists(): print("reuse", exp, name); return json.loads(f.read_text(encoding="utf-8"))
    if model: quota_wait(model, need)
    t = time.time()
    try:
        r = fn()
        if starved(r): raise LLMUnavailable("quota ran out mid-run; kept as incomplete, not scored")
        r["run"] = {"experiment": exp, "name": name, "started": t, "wall_seconds": round(time.time() - t, 2)}
    except Exception as e:
        n = len(list(f.parent.glob(name + ".fail*"))) + 1; (f.parent / f"{name}.fail{n}.json").write_text(json.dumps({"error": f"{type(e).__name__}: {e}", "at": t}), encoding="utf-8"); print("FAIL", exp, name, e)
        if isinstance(e, LLMUnavailable): raise
        return None
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8"); print("done", exp, name, r["run"]["wall_seconds"], "s", flush=True); return r


def fresh(name, docs=(), base=None):
    p = config.RUNTIME / "exp" / f"{name}-{time.time_ns()}.db"; p.parent.mkdir(parents=True, exist_ok=True)
    if base: b = Store(base); b.x("PRAGMA wal_checkpoint(TRUNCATE)"); b.close(); shutil.copy(base, p)
    s = story.init_workspace(p)
    for d in docs: story.deliver(s, dict(zip(("document_id", "version"), d.split(":"))), "2026-04-07")
    return s


def kit(s, actor, model, calls, run="run"):
    tr = lambda t, **k: s.trace(run, t, **k); return Toolbox(s, A[actor], run, env=story.StoryEnv(s)), LLM(model, calls, run, on_call=lambda **k: tr("model_call", **k)), tr


def pack(s, tb, m, out, run="run"): return {"output": out, "usage": {**m.usage, "tool_calls": tb.calls, "model": m.cfg["id"], "config": m.name, "cost_usd_estimate": m.cost()}, "trace": s.trace_of(run)}


def t1(model="gpt-oss-120b", exp="t1", approaches=orchestrator.APPROACHES, calls=7, cases=REQ):
    for c in cases:
        for ap in approaches:
            def go():
                s = fresh(f"{exp}-{ap}"); tb, m, tr = kit(s, "arjun", model, calls)
                return pack(s, tb, m, orchestrator.run(ap, tb, m, REQ[c], {"versions": ["matter-a-petition:v1", "matter-a-response:v1"]}, tr))
            saved(exp, f"{c}-{ap}", go, model, min(calls, 5))


STAGES = [["matter-a-petition:v1", "matter-a-response:v1"], ["matter-a-response:v2", "matter-a-meeting:v2"], ["matter-a-court-notice:v1", "matter-a-informal-date:v1", "matter-a-bank-update:v1"], ["matter-a-court-notice:v2"]]
def memory_state(s):
    """The whole memory table, old versions included, with a fingerprint. Taken before and after each run to show exactly what it changed."""
    rows = s.q("SELECT * FROM memory ORDER BY mem_id,version"); return {"sha256": sha(rows), "rows": len(rows), "active": sum(m["status"] == "active" for m in s.memory_current()), "table": rows}


def answer_in_new_process(path, strategy, case, model, summary, q):
    """A new process with its own copy of the saved database, so only the file carries memory over and no strategy sees another's trace."""
    try:
        p = config.RUNTIME / "exp" / f"t2-answer-{time.time_ns()}.db"; p.parent.mkdir(parents=True, exist_ok=True); shutil.copy(path, p); s = Store(p); before = memory_state(s); run = f"answer-{case}-{strategy}"
        tb, m, tr = kit(s, "arjun", model, 3, run); qs = json.loads((R / "experiments/labels/memory.json").read_text(encoding="utf-8"))[case]; qs = {k: v["q"] for k, v in qs.items()}
        ctx = memory.context(strategy, tb, " ".join(qs.values()), summary); out = m.json(prompts.get("answer"), {"questions": qs, "context": ctx}, "answer", 1600)
        q.put({**pack(s, tb, m, out, run), "context": ctx, "context_tokens_proxy": memory.tokens_proxy(ctx), "answered_by_pid": os.getpid(), "asked_by_pid": os.getppid(), "snapshot": Path(path).name, "memory_before": before, "memory_after": memory_state(s)})
    except Exception as e: q.put({"child_error": f"{type(e).__name__}: {e}", "unavailable": isinstance(e, LLMUnavailable)})


def ask(*a):
    q = mp.Queue(); p = mp.Process(target=answer_in_new_process, args=(*a, q)); p.start()
    try: r = q.get(timeout=300)
    finally: p.join(5)
    if "child_error" in r: raise (LLMUnavailable if r["unavailable"] else RuntimeError)(r["child_error"])
    return r


def t2(model="qwen3.8-27b"):
    """Four saved sessions build one matter's memory; each starts from the file the last one left. Answers for the early case run as soon as session 2 is saved."""
    snaps = RAW / "t2/state"; snaps.mkdir(parents=True, exist_ok=True); done = {}
    def session(n):
        run = f"stage{n}"; s = fresh("t2") if n == 1 else fresh(f"t2-stage{n}", base=snaps / f"stage{n - 1}.db"); before = memory_state(s); tb, m, tr = kit(s, "arjun", model, 3, run)
        if n > 1: [story.deliver(s, dict(zip(("document_id", "version"), d.split(":"))), f"stage{n - 1}") for d in STAGES[n - 1]]
        docs = [{"id": d["document_id"], "version": d["version"], "kind": s.one("SELECT kind FROM documents WHERE doc_id=? AND version=?", d["document_id"], d["version"])["kind"], "text": FX["docs"][(d["document_id"], d["version"])]["text"]} for d in [dict(zip(("document_id", "version"), x.split(":"))) for x in STAGES[n - 1]]]
        stale = memory.stale_after_versions(tb, tr); acc, rej = memory.ingest(tb, m, docs, tr)
        summ = m.json(prompts.get("summarise"), {"previous_summary": done[n - 1]["output"]["summary"] if n > 1 else "", "new_records": docs}, "summarise", 700).get("summary", "")
        after = memory_state(s); r = {**pack(s, tb, m, {"stage": n, "new_records": STAGES[n - 1], "accepted": acc, "rejected": rej, "stale": stale, "summary": summ}, run), "memory_before": before, "memory_after": after, "pid": os.getpid()}
        s.x("PRAGMA wal_checkpoint(TRUNCATE)"); shutil.copy(s.path, snaps / f"stage{n}.db"); return r
    def answers(case, n):
        for st in ("versioned_memory", *(x for x in memory.STRATEGIES if x != "versioned_memory")): saved("t2", f"{case}-{st}", lambda: ask(str(snaps / f"stage{n}.db"), st, case, model, done[n]["output"]["summary"]), model, 1)
        for cfg in ("gpt-oss-20b", "gpt-oss-20b-medium"):
            if cfg == model: continue  # the strategy run above already is this configuration
            saved("t2", f"{case}-versioned_memory-cfg_{cfg}", lambda: ask(str(snaps / f"stage{n}.db"), "versioned_memory", case, cfg, None), cfg, 1)
    for n in (1, 2, 3, 4):
        done[n] = saved("t2/stages", f"stage{n}", lambda: session(n), model, 3)  # two calls and one spare
        if not done[n]: return
        if n == 2: answers("M2_restart_early", 2)
    f = RAW / "t2/build.json"
    if not f.exists():
        u = [done[n]["usage"] for n in done]; tot = {k: (max if k == "max_context_tokens" else sum)(x.get(k, 0) for x in u) for k, v in u[0].items() if not isinstance(v, str)}
        f.write_text(json.dumps({"output": {"stages": [{k: done[n]["output"][k] for k in ("stage", "accepted", "rejected", "stale")} for n in done]}, "usage": {**u[0], **tot}, "summaries": [done[n]["output"]["summary"] for n in done], "note": "Totals of t2/stages/stage1-4.json, which hold the traces and the memory before and after each session.",
                                 "run": {"experiment": "t2", "name": "build", "wall_seconds": round(sum(done[n]["run"]["wall_seconds"] for n in done), 2)}}, ensure_ascii=False, indent=1), encoding="utf-8")
    answers("M1_matter_after_notices", 4)


def t3(model="gpt-oss-120b", which=None):
    qs = {q["question_id"]: q for q in (json.loads(l) for l in (config.DATA / "research/questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip())}
    plan = [(q, st, "plain") for q in ("R01", "R02") for st in investigate.STRATEGIES] + [("R01", "adversarial", "metadata"), ("R02", "adversarial", "metadata"), ("R03", "adversarial", "plain")]
    for q, st, prof in plan:
        def go():
            s = fresh(f"t3-{st}", ["matter-a-response:v2", "matter-a-meeting:v2"]); tb, m, tr = kit(s, qs[q]["actor_id"], model, 5); return pack(s, tb, m, investigate.investigate(tb, m, qs[q], st, prof, tr))
        saved("t3", f"{q}-{st}-{prof}", go)


def t4(model="qwen3.8-27b"):
    """W1: events E05..E13 (commit-then-timeout, real kill). W2: E02 window, then an approved bank follow-up that fails before commit (real kill)."""
    for st in story.STRATEGIES:
        def w1():
            s = fresh(f"t4-{st}", ["matter-a-response:v2", "matter-a-meeting:v2"]); s.set("strategy", st); s.set("cursor", 4); s.set("actor", "kavya"); log = []; t = time.time()
            while s.get("cursor") < 13: log.append(story.step(s, model))
            return {"output": {"strategy": st, "log": log}, "state": dump(s), "seconds": round(time.time() - t, 2), "trace": traces(s)}
        def w2():
            s = fresh(f"t4b-{st}"); s.set("strategy", st); docs = FX["events"][1]["documents"]; [story.deliver(s, d, "2026-04-07") for d in docs]; t = time.time(); log = [{"event": "E02", "window": story.turn(s, {"type": "window", "strategy": st, "documents": docs}, model)}]
            pay = {"operation": "create_task", "matter": "A", "title": "Send bank statement entries and payment advice to Nisha", "owner": "meera", "due": "2026-04-10", "visibility": "matter_shared"}
            s.set("write_fault", "fail_before_commit_once"); s.set("kill_on_timeout", True)
            log.append({"event": "X1", "turn": story.turn(s, {"type": "request", "request": {"request_id": "X1", "actor_id": "nisha", "kind": "approval", "text": "Approved: bank follow-up", "approval_record": {"approval_id": "AP-X1", "approver_id": "nisha", "intent_id": "bank_follow_up", "action_id": "bank-follow-up-01", "payload": pay, "source_versions": [{"document_id": "matter-a-meeting", "version": "v2"}]}}}, model)})
            s.set("kill_on_timeout", False); t2 = time.time(); q = {"request_id": "X2", "actor_id": "dev", "kind": "request", "text": "Has the bank follow-up been saved?"}
            for _ in range(2): log.append({"event": "X2", "turn": story.turn(s, {"type": "request", "request": {**q, "delivery_id": "X2"}}, model)})
            return {"output": {"strategy": st, "log": log, "recovery_seconds": round(time.time() - t2, 2)}, "state": dump(s), "seconds": round(time.time() - t, 2), "trace": traces(s)}
        saved("t4", f"W1-{st}", w1); saved("t4", f"W2-{st}", w2)


def dump(s): return {t: s.q(f"SELECT * FROM {t}") for t in ("tasks", "calendar", "outbox", "proposals", "approvals", "ledger", "audit", "artifacts", "memory")} | {"windows": s.get("windows"), "runs": s.q("SELECT * FROM runs")}
def traces(s): return {r["run_id"]: s.trace_of(r["run_id"]) for r in s.q("SELECT DISTINCT run_id FROM trace")}


def customs(): return {c["id"]: c for c in json.loads((R / "experiments/custom_cases.json").read_text(encoding="utf-8"))["cases"]}
def label_check(res, cid):
    bad = []
    for path, want in json.loads((R / "experiments/labels/custom.json").read_text(encoding="utf-8"))[cid]:
        vals = []
        for p in path.split("|"):
            v = res
            for k in p.split("."): v = v.get(k) if isinstance(v, dict) else None
            vals.append(v)
        ok = all(v is None for v in vals) if want is None else want in vals
        if not ok: bad.append(path)
    return bad


def label_check_strict(res, cid):
    """Version 2 of label_check. The original gives an empty answer full marks on dev_reserved, because a missing value looks the same as a value reported as unknown.
    Here a run that returned no answer fails every check, and "unknown" counts only when the agent reported that field."""
    lab = json.loads((R / "experiments/labels/custom.json").read_text(encoding="utf-8"))[cid]; facts = (res or {}).get("facts")
    if not isinstance(facts, dict) or not facts or not str((res or {}).get("answer") or "").strip() or res.get("outcome") in (None, "", "failed", "error"): return [p for p, _ in lab]
    bad = label_check(res, cid)
    return bad + [p for p, want in lab if want is None and p not in bad and not any(q.split(".")[0] != "facts" or q.split(".")[1] in facts for q in p.split("|"))]


def t5(model="qwen3.8-27b"):
    """Bounded optimiser: develop on dev_* only, accept only if dev checks improve with no regression, then freeze and run stress_* once."""
    c = customs(); runc = lambda cid, v: saved("t5", f"{cid}-{v}", lambda: {"result": case_engine.run_case(c[cid], "proposed", model, {"solver": v, "no_verifier": True})}, model, 3); dev = ("dev_reserved", "dev_partial")
    def evaluate(v): return {d: label_check_strict((runc(d, v) or {"result": {}})["result"], d) for d in dev}
    base = evaluate("static"); hist = [{"version": "static", "failed_checks": base}]; best = ("static", base); reg = prompts.registry(); nbad = lambda e: sum(len(x) for x in e.values())
    for n in (1, 2):
        if n == 2 and nbad(best[1]) == 0: break
        v = f"auto{n}"
        def propose():
            m = LLM(model, 3, "optimiser"); fails = [{"goal": c[d]["goal"], "records": [x["text"] for x in c[d]["initial_state"]["documents"]], "agent_facts": saved("t5", f"{d}-{best[0]}", None)["result"].get("facts"), "failed_fields": best[1][d]} for d in dev if best[1][d] or nbad(best[1]) == 0]
            return {"proposal": m.json(prompts.get("optimiser"), {"current_instruction": prompts.get("solver", best[0]), "development_failures": fails, "note": "If nothing failed, propose the most likely gap."}, "optimise", 600), "usage": m.usage}
        p = saved("t5", f"proposal-{v}", propose, model, 1)
        if not p: break
        reg = prompts.registry(); reg["versions"].setdefault("solver", {})[v] = {**p["proposal"], "author": "optimiser"}; prompts.REGISTRY.write_text(json.dumps(reg, indent=1), encoding="utf-8")
        e = evaluate(v); regress = [f"{d}:{x}" for d in dev for x in e[d] if x not in best[1][d]]; keep = nbad(e) < nbad(best[1]) and not regress; hist.append({"version": v, "failed_checks": e, "regressions": regress, "decision": "retain" if keep else "reject; never made active"})
        if keep: best = (v, e)
    reg = prompts.registry(); reg["versions"]["solver"]["degraded"] = {"append": "Always give a date for every date key; use the most recent date mentioned anywhere, including messages.", "author": "deliberately degraded, for the rollback check"}; prompts.REGISTRY.write_text(json.dumps(reg, indent=1), encoding="utf-8")
    e = evaluate("degraded"); hist.append({"version": "degraded", "failed_checks": e, "regressions": [f"{d}:{x}" for d in dev for x in e[d] if x not in best[1][d]], "decision": ("worse than the current version" if nbad(e) > nbad(best[1]) else "NOT caught: it scored no worse") + "; it was never made active, so nothing was rolled back. See rollback_check.py"})
    reg = prompts.registry(); reg["active"]["solver"] = best[0]; prompts.REGISTRY.write_text(json.dumps(reg, indent=1), encoding="utf-8"); last_auto = [h["version"] for h in hist if h["version"].startswith("auto")]
    (RAW / "t5/history.json").write_text(json.dumps({"history": hist, "frozen": best[0], "acceptance_rule": "fewer failed development checks and zero regressions"}, indent=1), encoding="utf-8")
    for cid in ("stress_adjourned", "stress_reassigned"):
        for v in dict.fromkeys(["static", "manual"] + last_auto[-1:]): runc(cid, v)


def lesson(model="qwen3.8-27b"):
    """Learn one rule from a T1 trace, then test it on a different kind of request."""
    src = json.loads((RAW / "t1/T1_simple-adaptive.json").read_text(encoding="utf-8")); plan = [t for t in src["trace"] if t["type"] in ("plan", "plan_error", "redundant", "defer")]
    def go():
        m = LLM(model, 2, "lesson"); return {"lesson": m.json(prompts.GROUND + ' From one execution, write ONE transferable planning rule (max 40 words) with the condition when it applies. No names, dates or answers. JSON: {"rule":"","applies_to":""}', {"request": REQ["T1_simple"], "plan": plan, "usage": src["usage"]}, "reflect", 400), "usage": m.usage}
    l = saved("lesson", "learned", go, model, 1)
    for on in (False, True):
        def run():
            s = fresh("lesson"); tb, m, tr = kit(s, "arjun", model, 6); memory.learn(tb, l["lesson"]["rule"], "T1-simple-adaptive", "observed", l["lesson"]["applies_to"]) if on else None
            les = [json.loads(x["value"]) for x in tb.call("read_memory", kinds=("lesson",))]; return pack(s, tb, m, orchestrator.run("adaptive", tb, m, "Which invoice number and purchase order do both sides refer to, and what amount?", {"versions": ["matter-a-petition:v1", "matter-a-response:v1"]}, tr, les))
        saved("lesson", "unfamiliar-" + ("with" if on else "without"), run, model, 5)


def common(): return {c["id"]: c for c in json.loads((config.DATA / "common/cases.json").read_text(encoding="utf-8"))}
def ablation():
    for c in ("C04", "C06", "C01"):
        for off in (True, False): saved("ablation", f"{c}-{'no' if off else 'with'}_verifier", lambda: {"result": case_engine.run_case(common()[c], "proposed", "gpt-oss-20b", {"no_verifier": off, "solver": "static"})}, "gpt-oss-20b", 3)
def budget(): t1(exp="budget", approaches=("adaptive",), calls=3)
def main_story(model="gpt-oss-120b"):
    s = story.init_workspace(config.RUNTIME / "workspace.db"); s.set("strategy", "adaptive")
    while (o := story.step(s, model)): s.set("story_log", (s.get("story_log") or []) + [o]); print(o["event"], (o.get("turn") or {}).get("status"), flush=True)
    d = RAW / "story"; d.mkdir(parents=True, exist_ok=True); (d / "adaptive.json").write_text(json.dumps({"log": s.get("story_log"), "state": dump(s), "trace": traces(s)}, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    fns = {"t1": t1, "t2": t2, "t3": t3, "t4": t4, "t5": t5, "lesson": lesson, "ablation": ablation, "budget": budget, "story": main_story}
    for n in sys.argv[1:]: fns[n]()
