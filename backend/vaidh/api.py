"""HTTP API for the UI. The trusted actor comes from the X-Actor scenario header; the assignment requires no login system."""
from __future__ import annotations
import asyncio, csv, json, os, threading, time, uuid
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from . import corpus, investigate, llm, memory, orchestrator, prompts, story
from .config import DEFAULT_MODEL, MODELS, RESULTS, RUNTIME
from .policy import Actor, load_actors
from .store import Store, canonical, now
from .tools import CATALOG, Denied, Toolbox

app = FastAPI(title="VAIDH")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["*"], allow_headers=["*"])
WS = RUNTIME / "workspace.db"
S: Store = story.init_workspace(WS)
_story_lock = threading.Lock()


def actor(x_actor: str = Header("nisha")) -> Actor:
    a = load_actors().get(x_actor)
    if not a: raise HTTPException(401, "unknown actor")
    return a


def team(a: Actor):
    if "team_internal" not in a.visibility: raise HTTPException(403, "This view contains internal firm work and is not shared with client representatives.")


def box(a, run="ui"): return Toolbox(S, a, run, env=story.StoryEnv(S), max_calls=60)


def guard(fn):
    try: return fn()
    except Denied as e: raise HTTPException(403, str(e))
    except (KeyError, ValueError) as e: raise HTTPException(404, str(e))


def may_see_run(a, r):
    """A run's trace can contain anything its requester could read, so a viewer needs at least the requester's visibility."""
    who = load_actors().get(r["actor"]); return bool(who) and r["matter"] in a.matters and (r["actor"] == a.id or set(who.visibility) <= set(a.visibility))


def visible_runs(a): return [{**r, "usage": json.loads(r["usage"] or "null"), "result": json.loads(r["result"] or "null")} for r in S.q("SELECT * FROM runs WHERE matter=? ORDER BY created_at DESC LIMIT 100", a.matter) if may_see_run(a, r)]


@app.get("/api/actors")
def actors(): return [{"id": a.id, "name": a.name, "role": a.role, "matter": a.matter, "visibility": a.visibility, "can_approve": a.can_approve, "can_execute": a.can_execute, "external": a.external} for a in load_actors().values()]


@app.get("/api/overview")
def overview(a: Actor = Depends(actor)):
    tb = box(a); docs = tb._docs(); runs = visible_runs(a); internal = "team_internal" in a.visibility
    return {"actor": a.name, "matter": a.matter, "clock": S.get("clock"), "documents": len(docs), "memory": len(tb.call("read_memory", k=500)), "tasks": tb.call("list_tasks")["tasks"], "calendar": tb.call("list_tasks")["calendar"],
            "pending": [p for p in S.q("SELECT * FROM proposals WHERE status='pending' AND matter=?", a.matter)] if internal else [], "runs": len(runs), "recent_runs": [{k: r[k] for k in ("id", "actor", "request", "status", "created_at", "usage")} for r in runs[:6]],
            "tokens": [{"run": r["id"], "input": (r["usage"] or {}).get("input_tokens", 0), "output": (r["usage"] or {}).get("output_tokens", 0)} for r in reversed(runs[:12])], "hearing": (lambda h: {"at": h["at"].isoformat(), "room": h["room"], **h["source"]} if h else None)(story.confirmed_hearing(tb)),
            "library": {"judgments": len(corpus.judgments()), "units": len(corpus.UNITS), "chunks_per_profile": 3262}, "denied": S.one("SELECT COUNT(*) n FROM audit WHERE decision='denied' AND actor=?", a.id)["n"]}


@app.get("/api/matters")
def matters(a: Actor = Depends(actor)):
    info = {"A": {"title": "Aster Components v Horizon Assemblies", "type": "Commercial payment dispute; disputed no-dues certificate"}, "B": {"title": "Malabar Trading and Coastal Devices", "type": "Supplier dispute"}}
    tb = box(a); mem = tb.call("read_memory", k=200)
    return [{"id": m, **info[m], "documents": tb.call("list_documents"), "facts": mem, "people": [{"name": x.name, "role": x.role} for x in load_actors().values() if m in x.matters], "artifacts": [{**r, "content": r["content"]} for r in S.artifacts_current() if a.can_read(r)]} for m in a.matters]


@app.get("/api/documents")
def documents(a: Actor = Depends(actor)): return [{k: d[k] for k in ("doc_id", "version", "kind", "visibility", "supersedes", "delivered_at", "sha")} for d in box(a)._docs(False)]
@app.get("/api/documents/{doc_id}")
def document(doc_id: str, version: str | None = None, a: Actor = Depends(actor)): return guard(lambda: box(a).call("read_document", id=doc_id, version=version))


@app.get("/api/library/search")
def lib_search(q: str, profile: str = "plain", k: int = 6):
    if profile not in ("plain", "metadata"): raise HTTPException(400, "profile must be plain or metadata")
    return corpus.search(q[:500], profile, min(k, 15))
@app.get("/api/library/judgments")
def lib_list(q: str = ""): return [{"document_id": d, "title": j["title"], "date": j["decision_date"], "words": j["word_count"]} for d, j in corpus.judgments().items() if q.lower() in j["title"].lower()][:60]
@app.get("/api/library/{doc}/unit/{unit}")
def lib_unit(doc: str, unit: str): return guard(lambda: corpus.read_unit(unit, doc))
@app.get("/api/library/{doc}/citations")
def lib_cites(doc: str): return guard(lambda: corpus.follow_citations(doc))
@app.get("/api/library/{doc}/passages")
def lib_pass(doc: str, q: str): return guard(lambda: corpus.passages(doc, q, 5))


@app.get("/api/memory")
def mem_list(a: Actor = Depends(actor)):
    rows = [m for m in S.q("SELECT * FROM memory ORDER BY mem_id,version DESC") if a.can_read(m)]; out = {}
    for m in rows: out.setdefault(m["mem_id"], {**m, "history": []})["history"].append({k: m[k] for k in ("version", "value", "status", "source_id", "source_version", "reason", "created_at")})
    return list(out.values())
class MemWrite(BaseModel): key: str = Field(min_length=1, max_length=80); value: str = Field(min_length=1, max_length=2000); source_id: str | None = None; visibility: str = "matter_shared"
@app.post("/api/memory")
def mem_write(b: MemWrite, a: Actor = Depends(actor)): team(a); return guard(lambda: box(a).call("write_memory", **b.model_dump()))
@app.delete("/api/memory/{mem_id}")
def mem_del(mem_id: str, a: Actor = Depends(actor)):
    team(a); m = S.one("SELECT * FROM memory WHERE mem_id=? ORDER BY version DESC LIMIT 1", mem_id)
    if not m or not a.can_read(m): raise HTTPException(404, "no such memory in your scope")
    S.memory_delete(mem_id, f"deleted by {a.id}"); S.audit(a.id, "delete_memory", mem_id, "allowed"); return {"deleted": True}


@app.get("/api/proposals")
def proposals(a: Actor = Depends(actor)):
    team(a); tb = box(a); st = tb.call("list_tasks"); return {"proposals": [{**p, "payload": json.loads(p["payload"]), "sources": json.loads(p["sources"])} for p in S.q("SELECT * FROM proposals WHERE matter=? ORDER BY updated_at DESC", a.matter)], **st, "can_approve": a.can_approve, "can_execute": a.can_execute}
@app.post("/api/proposals/{pid}/{decision}")
def decide(pid: str, decision: str, a: Actor = Depends(actor)):
    team(a); p = S.one("SELECT * FROM proposals WHERE id=? AND matter=?", pid, a.matter)
    if not p: raise HTTPException(404, "no such proposal")
    if decision == "execute":
        ap = S.one("SELECT * FROM approvals WHERE intent=? AND matter=? AND status='approved' ORDER BY created_at DESC LIMIT 1", p["intent"], a.matter)
        if not ap: raise HTTPException(409, "This proposal has no approval yet.")
        r = story.execute(S, box(a), ap, lambda t, **k: S.trace("ui", t, **k))
        if r["status"] == "blocked": raise HTTPException(409, r["reason"])
        return r
    if not a.can_approve: S.audit(a.id, decision, pid, "denied", "not an approver"); raise HTTPException(403, "Only the matter's approver can decide this.")
    if p["status"] != "pending": raise HTTPException(409, f"proposal is already {p['status']}")
    if decision == "approve":
        if p["operation"] not in ("create_task", "create_calendar_reminder"): raise HTTPException(409, "This is a question to answer, not an action to approve.")
        aid = f"{p['intent']}-{uuid.uuid4().hex[:6]}"; S.insert("approvals", id="AP-" + uuid.uuid4().hex[:8], approver=a.id, matter=a.matter, action_id=aid, intent=p["intent"], payload=p["payload"], sources=p["sources"], status="approved", created_at=now()); st = "approved"
    elif decision == "reject": st = "rejected"
    else: raise HTTPException(400, "unknown decision")
    S.x("UPDATE proposals SET status=?,updated_at=? WHERE id=?", st, now(), pid); S.audit(a.id, decision, pid, "allowed", "exact payload and source versions"); return {"status": st}


class Ask(BaseModel): text: str = Field(min_length=3, max_length=2000); approach: str = "adaptive"; profile: str = "plain"; model: str = DEFAULT_MODEL; max_calls: int = Field(8, ge=2, le=20)
@app.post("/api/runs")
def start(b: Ask, a: Actor = Depends(actor)):
    if b.approach not in orchestrator.APPROACHES or b.model not in MODELS: raise HTTPException(400, "unknown approach or model")
    if not os.environ.get("GROQ_API_KEY"): raise HTTPException(503, "No Groq API key is configured. Add GROQ_API_KEY to .env and restart the API.")
    rid = "ui-" + uuid.uuid4().hex[:8]; S.insert("runs", id=rid, kind="command", actor=a.id, matter=a.matter, request=b.text, strategy=b.approach, status="running", result=None, usage=None, created_at=now(), finished_at=None)
    def go():
        tr = lambda t, **k: S.trace(rid, t, **k); m = llm.LLM(b.model, b.max_calls, rid, on_call=lambda **k: tr("model_call", **k)); tb = Toolbox(S, a, rid); st, res = "completed", {}
        try:
            les = [json.loads(x["value"]) for x in tb.call("read_memory", kinds=("lesson",))]
            r = orchestrator.run(b.approach, tb, m, b.text, {"versions": [f"{d['doc_id']}:{d['version']}" for d in tb._docs()], "profile": b.profile}, tr, les); res = {"final": r["final"], "plan": r["plan"], "outputs": {k: v for k, v in r["outputs"].items()}}
            if not r["final"]: st = "incomplete"
        except Exception as e: st, res = "failed", {"error": f"{type(e).__name__}: {e}"}; tr("worker_error", **res)
        S.x("UPDATE runs SET status=?,result=?,usage=?,finished_at=? WHERE id=?", st, canonical(res), canonical({**m.usage, "tool_calls": tb.calls, "cost_usd_estimate": m.cost(), "model": m.cfg["id"]}), now(), rid)
    threading.Thread(target=go, daemon=True).start(); return {"run_id": rid}


def own_run(rid, a):
    r = S.one("SELECT * FROM runs WHERE id=?", rid)
    if not r or not may_see_run(a, r): raise HTTPException(404, "no such run in your scope")
    return r
@app.get("/api/runs")
def runs(a: Actor = Depends(actor)): return visible_runs(a)
@app.get("/api/runs/{rid}")
def run(rid: str, a: Actor = Depends(actor)):
    r = own_run(rid, a); tr = [{k: v for k, v in t.items() if k != "prompt"} for t in S.trace_of(rid)]; return {**r, "result": json.loads(r["result"] or "null"), "usage": json.loads(r["usage"] or "null"), "trace": tr}
@app.get("/api/runs/{rid}/stream")
async def stream(rid: str, actor_id: str = "nisha"):
    own_run(rid, actor(actor_id))
    async def gen():
        last = 0
        while True:
            for r in S.q("SELECT * FROM trace WHERE run_id=? AND seq>? ORDER BY seq", rid, last):
                last = r["seq"]; d = json.loads(r["data"]); d.pop("prompt", None); yield f"data: {json.dumps({'seq': last, 'ts': r['ts'], 'type': r['type'], **d}, default=str)}\n\n"
            st = S.one("SELECT status FROM runs WHERE id=?", rid)["status"]
            if st != "running": yield f"event: done\ndata: {json.dumps({'status': st})}\n\n"; return
            await asyncio.sleep(0.4)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def matter_a(a):
    team(a)
    if "A" not in a.matters: raise HTTPException(403, "The connected story belongs to matter A.")
def redact(a, o):
    """Keep event progress visible, but hide the content of turns that belong to someone with wider or different access."""
    def f(t):
        r = t and t.get("run_id") and S.one("SELECT * FROM runs WHERE id=?", t["run_id"])
        return t if not r or may_see_run(a, r) else {"run_id": t["run_id"], "status": t["status"], "result": {"answer": "Result is limited to its requester's access level."}}
    return {k: f(v) if k in ("turn", "accompanying") else ({"run_id": v["run_id"], "status": v["status"]} if k == "window" and v else v) for k, v in o.items()}


@app.get("/api/story")
def story_state(a: Actor = Depends(actor)):
    matter_a(a); ev = story.fixture()["events"]; c = S.get("cursor"); return {"cursor": c, "total": len(ev), "clock": S.get("clock"), "strategy": S.get("strategy") or "adaptive", "done": [{"event_id": e["event_id"], "type": e["type"], "at": e["logical_time"]} for e in ev[:c]], "busy": _story_lock.locked(), "log": [redact(a, o) for o in S.get("story_log") or []]}
@app.post("/api/story/next")
def story_next(a: Actor = Depends(actor)):
    matter_a(a)
    if not _story_lock.acquire(blocking=False): raise HTTPException(409, "An event is already being processed.")
    try:
        o = story.step(S)
        if o: S.set("story_log", (S.get("story_log") or []) + [o])
        return redact(a, o) if o else {"event": None, "message": "The story is complete."}
    finally: _story_lock.release()


@app.get("/api/audit")
def audit(a: Actor = Depends(actor)):
    team(a); ids = [x.id for x in load_actors().values() if set(x.matters) & set(a.matters)]; return [r for r in S.q("SELECT * FROM audit ORDER BY seq DESC LIMIT 400") if r["actor"] in ids]
@app.get("/api/experiments")
def experiments(a: Actor = Depends(actor)):
    team(a); f = RESULTS / "results.csv"; return {"rows": list(csv.DictReader(f.open(encoding="utf-8"))) if f.exists() else [], "status": json.loads((RESULTS / "status.json").read_text(encoding="utf-8")) if (RESULTS / "status.json").exists() else [], "files": sorted(p.name for p in RESULTS.glob("*.json"))}
@app.get("/api/settings")
def settings(): return {"llm_configured": bool(os.environ.get("GROQ_API_KEY")), "default_model": DEFAULT_MODEL, "models": {k: {"id": v["id"], "usd_in_per_m": v["in"], "usd_out_per_m": v["out"]} for k, v in MODELS.items()}, "quota": llm.quota(), "tools": CATALOG, "specialists": orchestrator.SPECIALISTS, "approaches": orchestrator.APPROACHES, "investigation": investigate.STRATEGIES, "memory": memory.STRATEGIES, "workflow": story.STRATEGIES, "prompts": prompts.registry()}
