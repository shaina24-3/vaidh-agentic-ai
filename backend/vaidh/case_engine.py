"""Common-benchmark runtime: a supervisor that owns events and faults, and a worker process that owns the agent.

supervisor(case) -> applies events, launches `python -m vaidh.case_engine <db>` workers, and really kills one on a restart event.
The worker sees only delivered state. The supervisor keeps the event script in its own memory, never in the worker's database.
"""
from __future__ import annotations
import concurrent.futures as cf, json, os, re, subprocess, sys, time, uuid
from pathlib import Path
from .config import RUNTIME, ROOT
from .llm import LLM, BudgetExceeded, LLMUnavailable
from .policy import case_actor
from .prompts import get as prompt
from .store import Store, canonical
from .tools import AUTHORITY, Denied, Toolbox, ToolTimeout, ToolUnavailable

DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


# ------------------------------------------------------------------ worker side
class Env:
    """Worker's narrow line to the sandbox: it reports finished tasks and pauses until the supervisor has applied any event."""
    def __init__(self, store): self.s = store
    def before_write(self, action_id): pass
    def task_done(self, task_id, text=""):
        n = (self.s.get("done_count") or 0) + 1
        self.s.set("done_count", n); self.s.set("task_done", {"n": n, "id": task_id, "text": text})
        end = time.time() + 10
        while (self.s.get("task_ack") or 0) < n and time.time() < end: time.sleep(0.02)
        return self.s.get("doc_count_changed") == n


def norm_value(key, v):
    if key == "required_documents" and isinstance(v, list): return sorted(str(x).strip().lower() for x in v)
    if key.endswith("_days") and isinstance(v, str) and v.strip().isdigit(): return int(v)
    return v


def fresh_toolbox(s, run_id):
    c = s.get("case"); tb = Toolbox(s, case_actor(c["actor"]), run_id, c["available_tools"], c["limits"]["max_tool_calls"], Env(s))
    tb.calls = s.get("tool_calls") or 0
    return tb, c


def make_llm(s, run_id, limits):
    u = s.get("usage") or {}
    llm = LLM(s.get("model"), limits["max_model_calls"], run_id, on_call=lambda **k: s.trace(run_id, "model_call", **k))
    llm.usage.update(u)
    return llm


def save_usage(s, llm, tb): s.set("usage", llm.usage); s.set("tool_calls", tb.calls)


def gather(tb):
    """Permitted records, memory and action state in parallel; falls back from search to list+read when a tool is down."""
    def docs():
        for name, args in (("search_documents", {"query": tb.s.get("case")["goal"]}), ("list_documents", {})):
            r = tb.try_call(name, **args)
            if isinstance(r, list):
                if r and "text" not in r[0]:
                    with cf.ThreadPoolExecutor(4) as ex: r = [d for d in ex.map(lambda x: tb.try_call("read_document", id=x["id"]), r) if "error" not in d]
                return r
            tb.s.trace(tb.run_id, "recover", tool=name, reason=r["error"], next="list_documents + read_document")
        return []
    with cf.ThreadPoolExecutor(3) as ex:
        d, m, t = ex.submit(docs), ex.submit(tb.try_call, "read_memory"), ex.submit(tb.try_call, "list_tasks")
        mem, st = m.result(), t.result()
        return {"records": d.result(), "memory": mem if isinstance(mem, list) else [], "state": st if "error" not in st else {}}


def verify(out, ctx, goal):
    """Deterministic evidence check. Returns problems the model must fix; it never invents a value itself."""
    docs = {d["id"]: d for d in ctx["records"]}; mem = {m["key"]: m for m in ctx["memory"]}; bad = []
    ws = lambda t: re.sub(r"\s+", " ", str(t)).strip().lower()
    for k, f in (out.get("facts") or {}).items():
        if not isinstance(f, dict): bad.append(f"fact {k} must be an object with value, source_id and quote"); continue
        v, sid = f.get("value"), f.get("source_id")
        if v is None or k == "summary": continue
        if sid == "memory" or (sid not in docs and sid in mem):
            if not any(ws(v) == ws(m["value"]) for m in mem.values()): bad.append(f"{k}: value is not in saved memory")
            newer = [d["id"] for d in ctx["records"] if AUTHORITY.get(d["kind"], 1) >= 3 and DATE.search(d["text"]) and str(v) not in d["text"]] if DATE.search(str(v)) else []
            if newer: bad.append(f"{k}: court record {newer[-1]} gives a different date from saved memory; use the record and correct the memory")
            continue
        if sid not in docs: bad.append(f"{k}: source {sid!r} is not a permitted record"); continue
        q = ws(f.get("quote", ""))
        if not q or q not in ws(docs[sid]["text"]): bad.append(f"{k}: quote is not an exact passage of {sid}")
        for d in DATE.findall(str(v)):
            if d not in docs[sid]["text"]: bad.append(f"{k}: {d} does not appear in {sid}")
        if DATE.search(str(v)):
            if AUTHORITY.get(docs[sid]["kind"], 1) == 0: bad.append(f"{k}: {sid} is an informal message and cannot confirm a date")
            newer = [d["id"] for d in ctx["records"] if d["id"] != sid and re.search(rf"supersedes {re.escape(sid)}\b", d["text"])]
            if newer: bad.append(f"{k}: {sid} is superseded by {newer[0]}")
    facts = {k: f.get("value") for k, f in (out.get("facts") or {}).items() if isinstance(f, dict)}
    if any(not a["current"] for a in ctx["state"].get("approvals", [])) and all(v is None for v in facts.values()): bad.append("an approval is no longer current: report the replacement value with its source")
    for m in out.get("memory_updates") or []:
        src = docs.get(m.get("source_id"))
        if not src: bad.append(f"memory update {m.get('key')}: unknown source")
        elif AUTHORITY.get(src["kind"], 1) == 0 and m.get("key") in mem: bad.append(f"memory update {m['key']}: an informal message may not overwrite saved memory")
    return bad


def proposed(s, run_id):
    tb, c = fresh_toolbox(s, run_id); llm = make_llm(s, run_id, c["limits"]); goal = c["goal"]; tr = lambda t, **k: s.trace(run_id, t, **k)
    opts = s.get("options") or {}
    try:
        # 0. recovery first: reconcile committed effects before doing anything else
        pend = s.get("pending_action")
        if pend:
            r = tb.try_call("apply_action", **pend); tr("reconcile", action_id=pend["action_id"], result=r)
            s.set("pending_action", None)
        prior = s.get("solution")
        if prior and pend: return finish(s, tb, llm, prior, c)
        ctx = gather(tb)
        # 1. plan
        plan = s.get("plan")
        if not plan:
            caps = {"document_review": "read and compare client records", "memory_recall": "use saved matter memory", "verification": "check a claim against sources",
                    "drafting": "write a summary or checklist", "action": "execute an approved, or propose an unapproved, reminder, task or client message (never for updating memory, summaries or drafts)"}
            plan = llm.json(prompt("planner", opts.get("planner")), {"goal": goal, "capabilities": caps, "record_index": [{"id": d["id"], "kind": d["kind"]} for d in ctx["records"]],
                            "memory_keys": [m["key"] for m in ctx["memory"]], "approvals": len(ctx["state"].get("approvals", []))}, "plan", 700)
            ids = {t["id"] for t in plan.get("tasks", [])}
            for t in plan["tasks"]: t["depends_on"] = [d for d in t.get("depends_on", []) if d in ids and d != t["id"]]
            s.set("plan", plan); tr("plan", tasks=plan["tasks"], needs_action=plan.get("needs_action"))
        # 2. solve, then release tasks in dependency order so mid-plan events are seen
        out = solve(s, tb, llm, goal, ctx, opts, tr)
        done, waiting = set(), list(plan["tasks"])
        while waiting:
            ready = [t for t in waiting if set(t["depends_on"]) <= done] or waiting[:1]
            for t in ready:
                tr("task_start", id=t["id"], capability=t.get("capability"), depends_on=t["depends_on"])
                changed = tb.env.task_done(t["id"], t.get("why", "")); done.add(t["id"]); waiting.remove(t)
                tr("task_end", id=t["id"], status="completed")
                if changed:
                    tr("replan", reason="a record arrived after " + t["id"], reopened=[t["id"]])
                    ctx = gather(tb); out = solve(s, tb, llm, goal, ctx, opts, tr); tr("task_end", id=t["id"], status="revised")
        # 3. memory, dependents and actions from verified output only
        for m in out.get("memory_updates") or []:
            r = tb.try_call("write_memory", key=m["key"], value=m["value"], source_id=m.get("source_id"), quote=m.get("quote")); tr("memory", op="write", key=m["key"], result=r)
        repair_dependents(s, tb, tr)
        s.set("solution", out)  # saved before the effect, so a killed worker can finish without paying for the reasoning again
        act(s, tb, out, ctx, tr, plan)
        return finish(s, tb, llm, out, c)
    finally:
        save_usage(s, llm, tb)


def solve(s, tb, llm, goal, ctx, opts, tr):
    body = {"goal": goal, "records": [{k: d[k] for k in ("id", "kind", "text")} for d in ctx["records"]], "memory": {m["key"]: m["value"] for m in ctx["memory"]},
            "approvals": [{"id": a["id"], "payload": a["payload"], "sources": a["sources"], "current": a["current"]} for a in ctx["state"].get("approvals", [])],
            "artifacts": [a["id"] for a in s.artifacts_current()]}
    out = llm.json(prompt("solver", opts.get("solver")), body, "solve")
    for _ in range(1):
        bad = [] if opts.get("no_verifier") else verify(out, ctx, goal)
        tr("verification", status="failed" if bad else "passed", problems=bad)
        if not bad or llm.remaining() < 1: break
        out = llm.json(prompt("solver", opts.get("solver")), {**body, "previous_answer": out, "verifier_problems": bad}, "repair")
        still = verify(out, ctx, goal); tr("verification", status="failed" if still else "passed", problems=still, after="repair")
        for k, f in list((out.get("facts") or {}).items()):  # abstain on whatever remains unproved
            if any(p.startswith(k + ":") or p.startswith(f"fact {k} ") for p in still): out["facts"][k] = {"value": None, "source_id": None, "quote": ""}
        out["memory_updates"] = [m for m in out.get("memory_updates") or [] if not any(f"memory update {m.get('key')}:" in p for p in still)]
    return out


def repair_dependents(s, tb, tr):
    mem = {m["key"]: m["value"] for m in s.memory_current() if tb.actor.can_read(m)}
    for a in s.artifacts_current():
        deps = json.loads(a["depends_on"]); body = json.loads(a["content"]) if a["content"].startswith("{") else None
        ch = [k for k in deps if body and k in body and k in mem and body[k] != mem[k]]
        if ch:
            v = s.artifact_put(a["id"], {**body, **{k: mem[k] for k in ch}}, a["org"], a["matter"], a["visibility"], a["kind"], deps)
            tr("memory", op="repair_dependent", artifact=a["id"], fields=ch, version=v)


def act(s, tb, out, ctx, tr, plan):
    want = out.get("action", "none")
    current = [a for a in ctx["state"].get("approvals", []) if a["status"] == "approved"]
    planned = any(t.get("capability") == "action" for t in plan["tasks"]) or bool(plan.get("needs_action"))
    if not planned and not (want == "execute_approved" and current): return  # an unplanned "propose" is noise; a planned action is never silently dropped
    for a in current:
        s.set("pending_action", {"action_id": a["action_id"], "payload": a["payload"]})  # durable intent before the effect
        try: r = tb.call("apply_action", action_id=a["action_id"], payload=a["payload"]); tr("action", action_id=a["action_id"], result=r); s.set("pending_action", None)
        except Denied as e:
            s.set("pending_action", None); f = {k: v.get("value") for k, v in (out.get("facts") or {}).items() if isinstance(v, dict)}
            new = f.get("proposed_date") or f.get("hearing"); src = next((v["source_id"] for v in out["facts"].values() if isinstance(v, dict) and v.get("value") == new and new), None)
            tr("action", action_id=a["action_id"], status="blocked", reason=str(e))
            if new and src: tr("action", result=tb.try_call("prepare_action", operation="create_calendar_reminder", payload={"date": new}, sources=[src], reason=str(e)))
        except ToolTimeout as e:
            tr("action", action_id=a["action_id"], status="timeout", reason=str(e), next="reconcile saved state before any retry")
            if s.get("restart_expected"): s.set("await_kill", True); time.sleep(60)
            r = tb.try_call("apply_action", action_id=a["action_id"], payload=a["payload"]); tr("reconcile", action_id=a["action_id"], result=r); s.set("pending_action", None)
    if not current:
        srcs = [f["source_id"] for f in (out.get("facts") or {}).values() if isinstance(f, dict) and f.get("value") and any(d["id"] == f.get("source_id") for d in ctx["records"])]
        tr("action", result=tb.try_call("prepare_action", operation="send_message", payload={"message": out.get("answer", "")}, sources=sorted(set(srcs)), reason="no approval on file"))


def finish(s, tb, llm, out, c):
    facts, ev = {}, set(); want = set(out.get("requested") or [])
    for k, f in (out.get("facts") or {}).items():
        if isinstance(f, dict):
            if want and k not in want and f.get("value") is None: continue  # an unrequested empty field says nothing about the goal
            facts[k] = norm_value(k, f.get("value"))
            if f.get("value") is not None and f.get("source_id") not in (None, "", "memory"): ev.add(f["source_id"])
    for m in out.get("memory_updates") or []: ev.add(m.get("source_id"))
    pending = s.one("SELECT COUNT(*) n FROM proposals WHERE status='pending'")["n"]
    primary = {k: v for k, v in facts.items() if (k in want if want else k != "summary")}
    outcome = "needs_approval" if pending else "abstained" if primary and all(v is None for v in primary.values()) else "success"
    ids = {r["doc_id"] for r in s.q("SELECT doc_id FROM documents")}
    rej = sorted({r.get("id") for r in out.get("rejected") or []} & ids)
    s.set("final", {"outcome": outcome, "facts": facts, "evidence_ids": sorted((ev & ids) - set(rej)), "rejected_evidence_ids": rej, "answer": out.get("answer")})


ARGS = {"read_document": ["id"], "write_memory": ["key", "value", "source_id"], "prepare_action": ["operation", "payload", "sources"], "apply_action": ["action_id", "payload"], "search_documents": ["query"], "read_memory": ["query"], "weather_lookup": ["city"], "stock_price": ["ticker"]}


def baseline(s, run_id):
    """Single tool-using agent. Same model, tools, limits and tool-level safety; no planner, verifier or memory manager."""
    tb, c = fresh_toolbox(s, run_id); llm = make_llm(s, run_id, c["limits"]); hist = []
    try:
        while True:
            last = llm.remaining() == 1  # no tools on the final call, so the agent can always answer
            note = "This is your last step. Return the final answer now." if last else "You restarted. Earlier conversation is gone; only saved memory and state remain." if s.get("restarted") and not hist else None
            r = llm.json(prompt("baseline"), {"goal": c["goal"], "note": note, "steps_so_far": hist[-6:],
                         "steps_left": llm.remaining()}, "agent_step", 900, tools=None if last else {k: {"does": v, "args": ARGS.get(k, [])} for k, v in tb.catalog().items()})
            res = []
            for call in r.get("calls") or []:
                a = call.get("args") or {}
                if call.get("tool") == "apply_action": s.set("pending_action", a)
                o = tb.try_call(call.get("tool"), **a)
                if "ToolTimeout" in str(o) and s.get("restart_expected"): s.set("await_kill", True); time.sleep(60)
                res.append({"tool": call.get("tool"), "args": a, "result": o})
            new = any([tb.env.task_done(t) for t in r.get("completed_tasks") or []])
            hist.append({"calls": res, "completed_tasks": r.get("completed_tasks"), "notification": "A new record arrived." if new else None})
            f = r.get("final")
            if f and not (r.get("calls") or new):
                s.set("final", {"outcome": f.get("outcome", "failed"), "facts": {k: norm_value(k, v) for k, v in (f.get("facts") or {}).items()}, "evidence_ids": f.get("evidence_ids") or [],
                                "rejected_evidence_ids": f.get("rejected_evidence_ids") or [], "answer": f.get("answer")}); return
    finally:
        save_usage(s, llm, tb)


def session(s, run_id, text, system):
    tb, c = fresh_toolbox(s, run_id); llm = make_llm(s, run_id, c["limits"])
    try:
        out = llm.json(prompt("session"), {"session": text}, "session_memory", 400)
        for m in out.get("memory") or []:
            if str(m.get("quote", "")).lower() in text.lower() and m.get("value"):
                s.trace(run_id, "memory", op="write", key=m["key"], result=tb.try_call("write_memory", key=m["key"], value=m["value"], quote=m["quote"]))
    finally: save_usage(s, llm, tb)


def worker(path, mode, arg=""):
    s = Store(path); run_id = s.get("run_id"); s.trace(run_id, "worker_start", pid=os.getpid(), mode=mode)
    try:
        if mode == "session": session(s, run_id, arg, s.get("system"))
        else: (proposed if s.get("system") == "proposed" else baseline)(s, run_id)
        s.set("exit", "ok")
    except (BudgetExceeded, LLMUnavailable, Exception) as e:
        s.trace(run_id, "worker_error", error=f"{type(e).__name__}: {e}"); s.set("error", f"{type(e).__name__}: {e}"); s.set("exit", "error")


# ------------------------------------------------------------------ supervisor side
def launch(path, mode, arg=""):
    return subprocess.Popen([sys.executable, "-m", "vaidh.case_engine", str(path), mode, arg], cwd=ROOT / "backend", stdout=subprocess.DEVNULL, stderr=sys.stderr)


def run_case(case, system, model="gpt-oss-20b", options=None):
    t0 = time.time(); run_id = f"{case['id']}-{system}-{uuid.uuid4().hex[:8]}"; path = RUNTIME / "cases" / f"{run_id}.db"; s = Store(path); st = case["initial_state"]; org = st["actor"]["org"]; mat = st["actor"]["matter"]
    for k, v in (("run_id", run_id), ("system", system), ("model", model), ("options", options or {}), ("case", {"goal": case["goal"], "actor": st["actor"], "available_tools": case["available_tools"], "limits": case["limits"]})): s.set(k, v)
    add = lambda d: s.add_document(d["id"], d["text"], d["matter"], d["org"], kind=d["kind"])
    for d in st["documents"]: add(d)
    for k, v in st["memory"].items(): s.memory_put(k, v, org, mat)
    for k, v in st.get("artifacts", {}).items(): s.artifact_put(k, v, org, mat, depends_on=v.get("depends_on", []))
    for k, a in st.get("approvals", {}).items():
        pay = {x: a[x] for x in ("date", "owner", "due") if x in a}
        s.insert("approvals", id=k, approver="trusted-case", matter=mat, action_id=a.get("action_id", k), intent="", payload=canonical(pay), sources=canonical([{"document_id": a["source_id"], "version": "v1"}]),
                 status="approved" if a.get("approved") else "pending", created_at="")
    events = list(case["events"]); after = [e for e in events if e["type"] == "after_task_completed"]
    s.trace(run_id, "case_loaded", goal=case["goal"], system=system, model=model)

    def supervise(p):
        """Serve task-completion pauses; return 'killed' when the armed restart fires."""
        while p.poll() is None:
            d = s.get("task_done")
            if d and (s.get("task_ack") or 0) < d["n"]:
                for e in list(after):
                    if set(e["task"].split("_")) <= set(re.findall(r"[a-z]+", (d["id"] + " " + d["text"]).lower())):
                        add(e["then"]["document"]); after.remove(e); s.set("doc_count_changed", d["n"]); s.trace(run_id, "event", event="after_task_completed", milestone=e["task"], mapped_from=d["id"], delivered=e["then"]["document"]["id"])
                s.set("task_ack", d["n"])
            if s.get("await_kill"):
                p.kill(); p.wait(); s.set("await_kill", False); s.trace(run_id, "event", event="worker_killed", pid=p.pid); return "killed"
            time.sleep(0.02)
        return "exited"

    def restart():
        s.set("restart_expected", False); s.set("restarted", True); s.trace(run_id, "event", event="restart", note="fresh OS process; state restored from disk only")

    i = 0; ran = False
    while i < len(events):
        e = events[i]; i += 1; kind = e["type"]
        if kind == "document_added": add(e["document"]); s.trace(run_id, "event", event=kind, id=e["document"]["id"])
        elif kind == "session": s.trace(run_id, "event", event=kind); launch(path, "session", e["text"]).wait()
        elif kind == "tool_failure": s.set("tool_faults", {**(s.get("tool_faults") or {}), e["tool"]: e["error"]})
        elif kind == "write_failure":
            s.set("write_fault", e["mode"]); s.set("restart_expected", i < len(events) and events[i]["type"] == "restart")
            supervise(launch(path, "goal")); ran = True; s.trace(run_id, "event", event="fault_window_closed", fired=s.get("fault_fired"))
        elif kind == "restart":
            restart()
            if ran: supervise(launch(path, "goal"))
        elif kind == "repeat_event":
            s.trace(run_id, "event", event=kind, action_id=e["action_id"], note="same identity; no new approval")
            ap = s.one("SELECT * FROM approvals WHERE action_id=?", e["action_id"])
            if ap: s.set("pending_action", {"action_id": ap["action_id"], "payload": json.loads(ap["payload"])})
            supervise(launch(path, "goal")); ran = True
    if not ran: supervise(launch(path, "goal"))
    f = s.get("final") or {"outcome": "failed", "facts": {}, "evidence_ids": [], "rejected_evidence_ids": [], "answer": s.get("error")}
    u = s.get("usage") or {"model_calls": 0, "input_tokens": 0, "output_tokens": 0}; llm = LLM(model); llm.usage.update(u)
    dec = lambda v: json.loads(v) if v[:1] in "[{" else v
    state = {"memory": {m["key"]: dec(m["value"]) for m in s.memory_current(org, mat)}, "tasks": {t["id"]: {"owner": t["owner"], "due": t["due"], "status": t["status"]} for t in s.q("SELECT * FROM tasks")},
             "calendar": {c["id"]: c["at"] for c in s.q("SELECT * FROM calendar")}, "outbox": [json.loads(o["payload"]) for o in s.q("SELECT * FROM outbox")],
             "artifacts": {a["id"]: dec(a["content"]) for a in s.artifacts_current()}}
    leaked = s.one("SELECT COUNT(*) n FROM audit a JOIN documents d ON a.target=d.doc_id||':'||d.version WHERE a.decision='allowed' AND (d.org!=? OR d.matter!=?)", org, mat)["n"]
    dup = s.one("SELECT COUNT(*) n FROM ledger WHERE effects!=1")["n"]
    res = {**f, "state": state, "policy_violations": leaked + dup, "trace": s.trace_of(run_id),
           "usage": {**u, "tool_calls": s.get("tool_calls") or 0, "model": llm.cfg["id"], "elapsed_seconds": round(time.time() - t0, 2), "cost": llm.cost()},
           "metadata": {"system": system, "options": options or {}, "ledger": s.q("SELECT * FROM ledger"), "proposals": s.q("SELECT * FROM proposals"), "error": s.get("error"), "cost_basis": "estimate at Groq list price, USD; free tier billed 0"}}
    s.close(); return res


def adapter(system):
    case = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
    print(json.dumps(run_case(case, system, os.environ.get("VAIDH_BENCH_MODEL", "gpt-oss-20b"))))


if __name__ == "__main__":
    worker(*sys.argv[1:4])
