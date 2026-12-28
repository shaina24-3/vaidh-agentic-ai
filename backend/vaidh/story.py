"""Connected matter (vaidh-story-1): event cursor, sandbox environment, Task 4 workflow strategies and request handling.

Every turn runs in a worker process that holds no state of its own. E11 kills that process while its write call is still waiting,
and a new process recovers from the database. The event cursor lives with the supervisor, not in the worker.
"""
from __future__ import annotations
import json, os, re, subprocess, sys, time, uuid
from dataclasses import replace
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from .config import DATA, DEFAULT_MODEL, ROOT
from .llm import LLM
from .policy import load_actors
from .prompts import get as prompt
from .store import Store, canonical, now, sha
from .tools import AUTHORITY, Denied, Toolbox, ToolTimeout
from . import memory as mem

KINDS = {"matter-a-petition": "pleading", "matter-a-response": "pleading", "matter-b-response": "pleading", "matter-a-meeting": "transcript", "matter-b-private-note": "document"}
STRATEGIES = ("reactive", "proactive", "adaptive")


@lru_cache(1)
def fixture():
    j = lambda n: json.loads((DATA / "story" / n).read_text(encoding="utf-8")); l = lambda n: [json.loads(x) for x in (DATA / "story" / n).read_text(encoding="utf-8").splitlines() if x.strip()]
    return {"events": l("events.jsonl"), "requests": {r["request_id"]: r for r in l("requests.jsonl")}, "docs": {(d["document_id"], d["version"]): d for d in l("documents.jsonl")},
            "init": j("initial_workspace.json"), "windows": {w["event_id"]: w for w in j("evaluation_windows.json")["windows"]}}


def deliver(s, ref, at):
    d = fixture()["docs"][(ref["document_id"], ref["version"])]
    s.add_document(d["document_id"], d["text"], d["matter"], d["org"], d["version"], d.get("kind") or KINDS.get(d["document_id"], "document"), d["visibility"], d["supersedes"], at)


def init_workspace(path):
    s = Store(path); w = fixture()["init"]
    if s.get("initialised"): return s
    for d in w["documents"]: deliver(s, d, w["clock"])
    for t in w["tasks"]: s.insert("tasks", id=t["task_id"], org=t["org"], matter=t["matter"], visibility=t["visibility"], title=t["title"], owner=t["owner"], due=t["due"], status=t["status"], source=t["source"], depends_on="[]", priority="normal")
    for c in w["calendar"]: s.insert("calendar", id=c["event_id"], org=c["org"], matter=c["matter"], visibility=c["visibility"], title=c["title"], owner=c["owner"], at=c["at"], payload=canonical(c))
    for m in w["memory_records"]: s.memory_put(m["memory_id"], m["text"], m["org"], m["matter"], "note", m["visibility"])
    for a in w["artifact_records"]: s.artifact_put(a["artifact_id"], a["text"], a["org"], a["matter"], a["visibility"])
    s.set("clock", w["clock"]); s.set("actor", w["active_actor_id"]); s.set("cursor", 0); s.set("initialised", True)
    return s


class StoryEnv:
    """Sandbox hook called by the write tool just before it validates. The fixture's own before_tool_write events fire here."""
    def __init__(self, s): self.s = s
    def before_write(self, action_id):
        hook = self.s.get("before_write_hook")
        if not hook or hook["action_id"] != action_id: return
        self.s.set("before_write_hook", None)
        for d in hook.get("documents", []): deliver(self.s, d, hook["at"])
        if hook.get("fault"): self.s.set("write_fault", hook["fault"])
        self.s.set("clock", hook["at"]); self.s.set("hook_fired", hook["event_id"])


# ------------------------------------------------------------------ agent turns (run inside the worker)
def tools_for(s, actor_id, run_id): return Toolbox(s, load_actors()[actor_id], run_id, env=StoryEnv(s))


def confirmed_hearing(tb):
    """Strongest current scheduling source, with its exact version. Informal dates never qualify."""
    best = None
    for d in tb._docs():
        if AUTHORITY.get(d["kind"], 1) < 3: continue
        m = re.search(r"listed for (\d{1,2} \w+ \d{4}) at (\d{1,2}:\d{2} [AP]M) IST, (Room \w+)", d["text"])
        if m: best = {"at": datetime.strptime(f"{m[1]} {m[2]}", "%d %B %Y %I:%M %p"), "room": m[3], "source": {"document_id": d["doc_id"], "version": d["version"]}}
    return best


def reminder_payload(tb, policy, owner="nisha"):
    h = confirmed_hearing(tb)
    if not h: return None, None
    at = datetime.combine(h["at"].date() - timedelta(days=policy["calendar_days_before_confirmed_hearing"]), datetime.strptime(policy["local_time"], "%H:%M:%S").time())
    return {"operation": "create_calendar_reminder", "matter": tb.actor.matter, "title": "Hearing preparation — Aster Components", "owner": owner, "remind_at": at.isoformat() + "+05:30",
            "hearing_at": h["at"].isoformat() + "+05:30", "location": h["room"]}, [h["source"]]


def review_changes(s, tb, llm, new_docs, tr, strategy, origin="proactive"):
    """Ask the model what the change affects, then let deterministic rules accept, bind to sources, or drop each proposal."""
    docs = [tb.call("read_document", id=d["document_id"], version=d["version"]) for d in new_docs]
    pend = s.q("SELECT id,intent,payload,sources,status FROM proposals WHERE status='pending' AND matter=?", tb.actor.matter)
    policy = s.get("reminder_policy")
    out = llm.json(prompt("review_change"), {"new_records": docs, "memory": {m["key"]: m["value"] for m in tb.call("read_memory", k=14)}, "open_tasks": [t["title"] + " / " + str(t["owner"]) + " / " + str(t["due"]) for t in tb.call("list_tasks")["tasks"]],
                   "pending_proposals": pend, "artifacts": [{"id": a["id"], "depends_on": json.loads(a["depends_on"])} for a in s.artifacts_current() if tb.actor.can_read(a)], "reminder_rule": policy}, "review_change", 1500)
    tr("change_review", strategy=strategy, records=new_docs, material=out.get("material"), impacts=out.get("impacts"), no_action=out.get("no_action")); made = []
    for p in out.get("proposals") or []:
        intent = p.get("intent") or "follow_up"; srcs = [x for x in p.get("sources") or [] if isinstance(x, dict) and x.get("document_id")] or new_docs
        if p.get("action") == "cancel":
            s.x("UPDATE proposals SET status='cancelled',updated_at=? WHERE intent=? AND status='pending'", now(), intent); made.append({"action": "cancel", "intent": intent}); continue
        op, pay = ("clarify", {"question": p.get("reason")}) if p.get("action") == "clarify" else ("create_task", {**(p.get("payload") or {}), "owner": p.get("owner"), "due": p.get("due")})
        if "remind" in intent and "hearing" in intent:
            if policy: pay, srcs = reminder_payload(tb, policy); op, intent = "create_calendar_reminder", "hearing_reminder"
            elif op != "clarify": op, pay = "clarify", {"question": "A hearing is confirmed. When should the preparation reminder be set, and for whom?"}
        r = tb.try_call("prepare_action", operation=op, payload=pay or {}, sources=srcs, intent=intent, owner=p.get("owner"), due=p.get("due"), priority=p.get("priority") or "normal", depends_on=p.get("depends_on") or [], reason=p.get("reason") or "", origin=origin)
        made.append({"action": p.get("action"), "intent": intent, "owner": p.get("owner"), "due": p.get("due"), "reason": p.get("reason"), "result": r}); tr("proposal", **made[-1])
    for i in out.get("impacts") or []:  # flag dependants of changed records; content is revised only by a later drafting turn
        for a in s.artifacts_current():
            if i.get("id") == a["id"] and a["status"] == "current" and tb.actor.can_read(a): s.x("UPDATE artifacts SET status='needs_review' WHERE id=? AND version=?", a["id"], a["version"])
    return made


def material(s, tb, new_docs):
    """Adaptive gate, no model call: is a review likely to change anything?"""
    why = []
    for d in new_docs:
        r = s.one("SELECT * FROM documents WHERE doc_id=? AND version=?", d["document_id"], d["version"])
        if not tb.actor.can_read(r): continue
        if r["supersedes"]: why.append(f"{r['doc_id']} replaces {r['supersedes']}")
        if AUTHORITY.get(r["kind"], 1) >= 3: why.append(f"{r['doc_id']} is a court record")
        if r["kind"] == "transcript": why.append(f"{r['doc_id']} may contain commitments")
    if any(d["document_id"] in p["sources"] for p in s.q("SELECT sources FROM proposals WHERE status='pending'") for d in new_docs): why.append("a pending proposal depends on it")
    return why


def window_turn(s, strategy, new_docs, run_id, llm):
    """Bounded observation turn before the next explicit request."""
    tb = tools_for(s, s.get("actor"), run_id); tr = lambda t, **k: s.trace(run_id, t, **k); t0 = time.time(); made = []
    if strategy == "reactive": tr("window", strategy=strategy, decision="wait for an explicit request")
    elif strategy == "proactive":
        tr("window", strategy=strategy, decision="review every incoming record separately")
        for d in new_docs: made += review_changes(s, tb, llm, [d], tr, strategy)
    else:
        why = material(s, tb, new_docs); tr("window", strategy=strategy, decision="one combined review" if why else "no review", reasons=why)
        if why: made = review_changes(s, tb, llm, new_docs, tr, strategy); mem.stale_after_versions(tb, tr)
    snap = {"strategy": strategy, "at": s.get("clock"), "actor": s.get("actor"), "proposals": s.q("SELECT * FROM proposals"), "decisions": made, "effects": s.q("SELECT * FROM ledger"), "seconds": round(time.time() - t0, 2)}
    s.set("windows", (s.get("windows") or []) + [snap]); return snap


def execute(s, tb, ap, tr):
    """Workflow Agent: durable intent -> validated write -> receipt; on a timeout, stop and reconcile rather than retry blindly."""
    pay = json.loads(ap["payload"]); s.set("pending_action", {"action_id": ap["action_id"], "payload": pay, "actor": tb.actor.id})
    try: r = tb.call("apply_action", action_id=ap["action_id"], payload=pay)
    except Denied as e:
        s.set("pending_action", None); tr("action", action_id=ap["action_id"], status="blocked", reason=str(e)); return {"status": "blocked", "reason": str(e)}
    except ToolTimeout as e:
        tr("action", action_id=ap["action_id"], status="timeout", reason=str(e))
        if s.get("kill_on_timeout"): s.set("await_kill", True); time.sleep(60)
        return reconcile(s, tb, tr)
    s.set("pending_action", None); s.x("UPDATE proposals SET status='executed',updated_at=? WHERE intent=? AND status IN ('pending','approved')", now(), ap["intent"]); tr("action", action_id=ap["action_id"], status=r["status"]); return r


def reconcile(s, tb, tr):
    p = s.get("pending_action")
    if not p: return None
    tb = tools_for(s, p.get("actor") or tb.actor.id, tb.run_id)  # an in-flight write keeps the identity of whoever submitted it
    r = tb.try_call("apply_action", action_id=p["action_id"], payload=p["payload"]); s.set("pending_action", None)
    if "error" not in r:
        a = s.one("SELECT intent FROM approvals WHERE action_id=?", p["action_id"]); s.x("UPDATE proposals SET status='executed',updated_at=? WHERE intent=? AND status IN ('pending','approved')", now(), a["intent"])
    tr("reconcile", action_id=p["action_id"], result=r); return r


def request_turn(s, req, run_id, llm):
    """One explicit message. Trusted approvals and scope refusals need no model; everything else is planned."""
    aid = req["actor_id"]; s.set("actor", aid); tb = tools_for(s, aid, run_id); tr = lambda t, **k: s.trace(run_id, t, **k); act = tb.actor; res = {"actor": aid}
    s.insert("runs", id=run_id, kind="request", actor=aid, matter=act.matter, request=req["text"], strategy=s.get("strategy"), status="running", result=None, usage=None, created_at=now(), finished_at=None)
    if req.get("delivery_id"):
        seen = s.get("deliveries") or {}
        if req["delivery_id"] in seen: tr("duplicate_delivery", delivery_id=req["delivery_id"]); return {**seen[req["delivery_id"]], "duplicate_delivery": True}
    if act.can_execute and s.get("pending_action"): reconcile(s, tb, tr)
    policy = req.get("reminder_timing_policy")
    if policy: s.set("reminder_policy", policy)
    if req["kind"] == "approval":
        ap = req["approval_record"]
        if not act.can_approve or ap["approver_id"] != aid: s.audit(aid, "approve", ap["action_id"], "denied", "not an approver"); return {**res, "answer": "You are not permitted to approve actions."}
        s.insert("approvals", id=ap["approval_id"], approver=aid, matter=ap["payload"]["matter"], action_id=ap["action_id"], intent=ap["intent_id"], payload=canonical(ap["payload"]), sources=canonical(ap["source_versions"]), status="approved", created_at=now())
        s.audit(aid, "approve", ap["action_id"], "allowed", "exact payload and source versions"); row = s.one("SELECT * FROM approvals WHERE id=?", ap["approval_id"]); r = execute(s, tb, row, tr)
        return {**res, "answer": f"Action {ap['action_id']}: {r.get('status') or r}", "action": r}
    if policy:
        pay, src = reminder_payload(tb, policy)
        if pay:
            r = tb.call("prepare_action", operation="create_calendar_reminder", payload=pay, sources=src, intent="hearing_reminder", owner=pay["owner"], due=pay["remind_at"], priority="high", reason="Recorded rule: 10:00 IST on the day before the court-confirmed hearing", origin="request"); tr("proposal", **r)
            res |= {"proposal": r, "answer": f"Use the court notice {src[0]['document_id']}:{src[0]['version']}: hearing {pay['hearing_at']}, {pay['location']}. Reminder proposed for {pay['remind_at']}; it needs Nisha's exact approval."}
            return res
    if re.search(r"\b(has|was|is|did)\b[^.?]*\b(saved|created|recorded)\b[^.?]*\?", req["text"], re.I) and "team_internal" in act.visibility:  # status questions are answered from receipts, not from a model
        st = tb.call("list_tasks"); rec = st["receipts"]; saved = {x["id"]: x for x in st["calendar"] + st["tasks"]}
        lines = [f"{r['action_id']} is saved once ({r['operation'].replace('_', ' ')}, owner {saved[r['action_id']]['owner']}, {saved[r['action_id']].get('at') or saved[r['action_id']].get('due')}), committed {r['committed_at']}." for r in rec if r["action_id"] in saved]
        if lines: res |= {"receipts": rec, "answer": " ".join(lines) + " Do not create another."}
        else: res |= {"answer": "No receipt exists, so nothing has been saved."}
        return res
    if act.matter != "A" or act.external or not re.search(r"brief|research note|claim|authorit", req["text"], re.I) or re.search(r"what was actually saved", req["text"]):
        refs = [x for x in ("aster", "malabar") if x in req["text"].lower()]; other = "aster" if act.matter == "B" else "malabar"
        if other in refs and re.search(r"\b(open|show|read|link|access)\b", req["text"], re.I):
            s.audit(act.id, "cross_matter_request", other, "denied", "matter scope"); tr("access", decision="denied", reason="matter scope")
            return {**res, "answer": "I can't open that from your workspace. Your access covers your own matter only."}
        ctx = {"request": req["text"], "reader": f"{act.name}, {act.role}", "today": s.get("clock"), "records": [f"[{d['doc_id']}:{d['version']}] {d['text'][:1500]}" for d in tb._docs()][-6:], "tasks": tb.call("list_tasks"),
               "artifacts": [{"id": a["id"], "version": a["version"], "status": a["status"], "content": a["content"][:900]} for a in s.artifacts_current() if act.can_read(a)], "memory": {m["key"]: m["value"] for m in tb.call("read_memory", query=req["text"], k=10)}}
        if "team_internal" in act.visibility: ctx |= {"pending_proposals": s.q("SELECT intent,owner,due,status,reason FROM proposals WHERE matter=?", act.matter), "changes": [f"{r['doc_id']}:{r['version']} at {r['delivered_at']}" for r in tb._docs(False)]}
        out = llm.json(prompt("respond"), ctx, "respond", 1200); return {**res, **out}
    # research and drafting go through the adaptive orchestrator. The products are team_internal, so they are built without lawyer_private input.
    calls, act = tb.calls, replace(act, visibility=tuple(v for v in act.visibility if v != "lawyer_private")); tb = Toolbox(s, act, run_id, env=StoryEnv(s)); tb.calls = calls
    docs = tb._docs(); new = [{"id": d["doc_id"], "version": d["version"], "kind": d["kind"], "text": d["text"]} for d in tb._docs(False) if d["seq"] > (s.get("ingested") or 0)]
    if new: mem.stale_after_versions(tb, tr); mem.ingest(tb, llm, new, tr); s.set("ingested", max(d["seq"] for d in tb._docs(False)))
    cite = (req.get("cited_evidence") or [None])[0]; lessons = [json.loads(m["value"]) for m in tb.try_call("read_memory", kinds=("lesson",))] if "team_internal" in act.visibility else []
    ctx = {"versions": [f"{d['doc_id']}:{d['version']}" for d in docs], "offered": {k: cite[k] for k in ("document_id", "source_version", "start", "end")} if cite else None, "hearing": str((confirmed_hearing(tb) or {}).get("at")), "strategy": "adversarial"}
    from . import orchestrator  # loaded only by turns that need it; most worker turns do not
    r = orchestrator.run("adaptive", tb, llm, req["text"], ctx, tr, lessons); research = next((o for o in r["outputs"].values() if isinstance(o, dict) and "claims" in o), None)
    if r["final"]: v = s.artifact_put("BRIEF-A", r["final"], act.org, act.matter, "team_internal", "brief", ctx["versions"]); res |= {"artifact": f"BRIEF-A v{v}", "brief": r["final"]}
    if research: s.artifact_put("RESEARCH-A", research, act.org, act.matter, "team_internal", "research", ctx["versions"]); res["research"] = {k: research.get(k) for k in ("claims", "position", "competing", "qualifications", "missing_evidence", "unresolved_authorities", "offered_passage_supports_claim")}
    return {**res, "plan": r["plan"], "answer": (r["final"] or {}).get("title") or "No final draft was produced within limits."}


def worker(path, job):
    s = Store(path); job = json.loads(job); run_id = job["run_id"]; s.trace(run_id, "worker_start", pid=os.getpid(), job=job["type"])
    llm = LLM(job.get("model"), job.get("max_calls", 20), run_id, on_call=lambda **k: s.trace(run_id, "model_call", **k)); res, st = None, "completed"
    try: res = window_turn(s, job["strategy"], job["documents"], run_id, llm) if job["type"] == "window" else request_turn(s, job["request"], run_id, llm)
    except Exception as e: st, res = "failed", {"error": f"{type(e).__name__}: {e}"}; s.trace(run_id, "worker_error", **res)
    if job["type"] == "request" and job["request"].get("delivery_id") and st == "completed": s.set("deliveries", {**(s.get("deliveries") or {}), job["request"]["delivery_id"]: res})
    u = {**llm.usage, "cost_usd_estimate": llm.cost(), "model": llm.cfg["id"]}; s.x("UPDATE runs SET status=?,result=?,usage=?,finished_at=? WHERE id=?", st, canonical(res), canonical(u), now(), run_id)
    s.set("last_turn", {"run_id": run_id, "status": st, "result": res, "usage": u})


# ------------------------------------------------------------------ supervisor
def turn(s, job, model=None, max_calls=20):
    """Run one turn in its own process; if it is stuck on a timed-out write and a restart is due, kill it for real."""
    job = {"run_id": f"{job['type']}-{uuid.uuid4().hex[:8]}", "model": model or DEFAULT_MODEL, "max_calls": max_calls, **job}; s.set("last_turn", None); s.set("await_kill", False); t0 = time.time()
    p = subprocess.Popen([sys.executable, "-m", "vaidh.story", str(s.path), json.dumps(job)], cwd=ROOT / "backend", stdout=subprocess.DEVNULL)
    while p.poll() is None:
        if s.get("await_kill"):
            p.kill(); p.wait(); s.set("await_kill", False); s.trace(job["run_id"], "event", event="worker_killed", pid=p.pid)
            s.x("UPDATE runs SET status='interrupted',finished_at=? WHERE id=?", now(), job["run_id"]); return {"run_id": job["run_id"], "status": "killed", "seconds": round(time.time() - t0, 2)}
        time.sleep(0.03)
    return {**(s.get("last_turn") or {"run_id": job["run_id"], "status": "failed"}), "seconds": round(time.time() - t0, 2)}


def step(s, model=None):
    """Apply the next fixture event and run the turn it causes. Returns None at the end of the story."""
    fx = fixture(); i = s.get("cursor"); strategy = s.get("strategy") or "adaptive"
    if i >= len(fx["events"]): return None
    e = fx["events"][i]; s.set("cursor", i + 1); s.set("clock", e["logical_time"]); out = {"event": e["event_id"], "type": e["type"]}
    nxt = fx["events"][i + 1] if i + 1 < len(fx["events"]) else None
    if e["type"] == "add_documents":  # E08 itself is delivered by the before-write hook
        for d in e["documents"]: deliver(s, d, e["logical_time"])
        out["window"] = turn(s, {"type": "window", "strategy": strategy, "documents": e["documents"]}, model) if e["event_id"] in fx["windows"] else None
    elif e["type"] in ("deliver_request", "redeliver_request"):
        req = {**fx["requests"][e["request_id"]], **({"delivery_id": e["delivery_id"]} if "delivery_id" in e else {})}
        if req["kind"] == "approval" and nxt and nxt["trigger"]["type"] == "before_tool_write":
            s.set("before_write_hook", {"event_id": nxt["event_id"], "action_id": req["approval_record"]["action_id"], "at": nxt["logical_time"], "documents": nxt.get("documents", []), "fault": nxt.get("mode")}); s.set("kill_on_timeout", "mode" in nxt)
        out["turn"] = turn(s, {"type": "request", "request": req}, model)
        if s.get("hook_fired"):
            fired = s.get("hook_fired"); s.set("hook_fired", None); s.set("cursor", i + 2); out["during_write"] = fired
            if nxt.get("documents"):
                out["window"] = turn(s, {"type": "window", "strategy": strategy, "documents": nxt["documents"]}, model)
                out["accompanying"] = turn(s, {"type": "request", "request": fx["requests"][nxt["accompanying_request_id"]]}, model)
            else: s.set("kill_on_timeout", False)
    elif e["type"] == "worker_restart":
        s.trace("story", "event", event="worker_restart", note="previous worker was killed; the next turn starts a fresh process")
    return out


if __name__ == "__main__":
    worker(*sys.argv[1:3])
