"""Task 1: four orchestration approaches over the same specialists, tools, model and limits. The adaptive one is a LangGraph state machine."""
from __future__ import annotations
import json, time
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict
from langgraph.graph import END, StateGraph
from .investigate import client_context, investigate
from .llm import BudgetExceeded
from .prompts import get as prompt

APPROACHES = ("single", "sequential", "parallel", "adaptive")
SPECIALISTS = {
    "read_records": "Look up facts in the client's own records (no model call).",
    "doc_intel": "Compare the parties' records: assertions, conflicts, version changes, commitments, missing proof.",
    "memory": "Recall saved matter facts and execution lessons (no model call).",
    "case_profile": "Metadata, document type and conclusion units for named or found judgments (no model call).",
    "research": "Investigate a legal question in the public judgment library, following citations and testing the other side.",
    "draft": "Write the final numbered work product or direct answer. Must depend on everything it uses.",
}


class Team:
    """Specialist agents. Outputs are structured dicts passed to dependents; every run is timed so overlap is visible in the trace."""
    def __init__(self, tb, llm, request, ctx, trace):
        self.tb, self.llm, self.req, self.ctx, self.trace, self.out, self.seen = tb, llm, request, ctx, trace, {}, []

    def run(self, task):
        cap = task["capability"]; t0 = time.time(); self.trace("task_start", id=task["id"], agent=cap, depends_on=task.get("depends_on", []))
        if (cap, task.get("input", "")) in self.seen: self.trace("redundant", id=task["id"], agent=cap)
        self.seen.append((cap, task.get("input", "")))
        try: out, st = getattr(self, "a_" + cap)(task), "completed"
        except BudgetExceeded: raise
        except Exception as e: out, st = {"error": f"{type(e).__name__}: {e}"}, "failed"
        self.out[task["id"]] = out
        self.trace("task_end", id=task["id"], agent=cap, status=st, seconds=round(time.time() - t0, 2), output=out if st == "failed" else {k: v for k, v in out.items() if k != "passages"} if isinstance(out, dict) else out)
        return out

    def a_read_records(self, t): return client_context(self.tb, self.ctx["versions"])
    def a_doc_intel(self, t): return self.llm.json(prompt("doc_intel"), {"request": self.req, "records": client_context(self.tb, self.ctx["versions"])}, "doc_intel", 1500)
    def a_memory(self, t): return {"facts": self.tb.try_call("read_memory", query=self.req, k=8), "lessons": self.tb.try_call("read_memory", kinds=("lesson",))}

    def a_case_profile(self, t):
        docs = [d for o in self.out.values() if isinstance(o, dict) for d in {p["document_id"] for p in (o.get("passages") or {}).values()}][:4] or \
               list(dict.fromkeys(h["document_id"] for h in self.tb.call("search_library", query=t.get("input") or self.req, profile=self.ctx.get("profile", "metadata"), k=3)))
        def one(d):
            u = lambda n: self.tb.try_call("read_unit", unit_id=n, document_id=d).get("data") or {}
            m, c, y = u("metadata"), u("conclusions"), u("document_type")
            return {"document_id": d, "title": m.get("display_title"), "type": y.get("label"), "outcome": c.get("outcome"), "conclusion": c.get("text", "")[:300], "note": "model-generated aid, not checked truth"}
        with ThreadPoolExecutor(4) as ex: return {"cases": list(ex.map(one, docs))}

    def a_research(self, t):
        q = {"question": t.get("input") or self.req, "context_versions": self.ctx["versions"], "seed_document_ids": self.ctx.get("seeds", []), "offered_passage": self.ctx.get("offered")}
        r = investigate(self.tb, self.llm, q, self.ctx.get("strategy", "adversarial"), self.ctx.get("profile", "plain"), self.trace)
        used = {e.get("pid") for c in r.get("claims") or [] for e in c.get("evidence") or []}
        return {**r, "passages": {k: v for k, v in r["passages"].items() if k in used}}

    def a_draft(self, t):
        deps = t.get("depends_on") or list(self.out); inputs = {}
        for d in deps:
            o = self.out.get(d)
            if isinstance(o, dict) and "claims" in o:
                o = {k: o[k] for k in ("claims", "position", "competing", "qualifications", "offered_passage_supports_claim", "missing_evidence", "next_enquiries", "unresolved_authorities") if k in o} | {"cases": {k: v["title"] for k, v in o["passages"].items()}}
            inputs[d] = o
        return self.llm.json(prompt("drafter"), {"request": self.req, "reader": self.tb.actor.name, "inputs": inputs, "hearing_date": self.ctx.get("hearing")}, "draft", 1700)


def _waves(team, tasks, trace):
    done, waiting, n = set(team.out), list(tasks), 0
    while waiting:
        ready = [t for t in waiting if set(t.get("depends_on", [])) <= done]
        if not ready: trace("plan_error", error="cyclic or missing dependency", tasks=[t["id"] for t in waiting]); ready = waiting[:1]
        n += 1; trace("wave", n=n, tasks=[t["id"] for t in ready], mode="parallel" if len(ready) > 1 else "sequential")
        with ThreadPoolExecutor(max(1, len(ready))) as ex: list(ex.map(team.run, ready))
        done |= {t["id"] for t in ready}; waiting = [t for t in waiting if t not in ready]


def check_plan(plan):
    """Plan-error rules used for every approach that plans."""
    ids = [t.get("id") for t in plan.get("tasks", [])]; bad = []
    if len(ids) != len(set(ids)): bad.append("duplicate task id")
    for t in plan.get("tasks", []):
        if t.get("capability") not in SPECIALISTS: bad.append(f"{t.get('id')}: unavailable capability {t.get('capability')!r}")
        for d in t.get("depends_on", []):
            if d not in ids: bad.append(f"{t.get('id')}: missing dependency {d}")
    drafts = [t for t in plan.get("tasks", []) if t.get("capability") == "draft"]
    if not drafts: bad.append("no final draft task")
    elif not drafts[-1].get("depends_on") and len(ids) > 1: bad.append("draft does not depend on its evidence")
    return bad


class S(TypedDict, total=False):
    plan: dict
    errors: list
    replans: int


def adaptive(team, trace, lessons=()):
    llm, tb = team.llm, team.tb

    def plan(state):
        body = {"goal": team.req, "capabilities": SPECIALISTS, "records": team.ctx["versions"], "lessons": list(lessons), "calls_left": llm.remaining(), "cost_note": "doc_intel=1 model call, research=2, draft=1, others=0"}
        if state.get("errors"): body["fix_these_plan_errors"] = state["errors"]
        p = llm.json(prompt("planner"), body, "plan", 700); errs = check_plan(p)
        trace("plan", tasks=p.get("tasks"), stop_condition=p.get("stop_condition"), clarifications=p.get("clarifications"), errors=errs)
        for e in errs: trace("plan_error", error=e)
        return {"plan": p, "errors": errs, "replans": state.get("replans", 0) + 1}

    def execute(state):
        ids = {t["id"] for t in state["plan"]["tasks"]}; ts = [t for t in state["plan"]["tasks"] if t.get("capability") in SPECIALISTS]
        for t in ts: t["depends_on"] = [d for d in t.get("depends_on", []) if d in ids and d != t["id"]]
        cost = {"doc_intel": 1, "research": 2, "draft": 1}
        while sum(cost.get(t["capability"], 0) for t in ts) > llm.remaining():  # defer, visibly, what the budget cannot cover
            drop = next((t for c in ("doc_intel", "research") for t in ts if t["capability"] == c), None)
            if not drop: break
            trace("defer", id=drop["id"], agent=drop["capability"], reason=f"only {llm.remaining()} model calls left"); ts.remove(drop)
            if drop["capability"] == "doc_intel": ts.insert(0, {"id": drop["id"], "capability": "read_records", "depends_on": [], "why": "cheaper substitute"})
        left = {t["id"] for t in ts}
        for t in ts: t["depends_on"] = [d for d in t["depends_on"] if d in left]
        _waves(team, ts, trace); return {}

    g = StateGraph(S); g.add_node("make_plan", plan); g.add_node("execute", execute); g.set_entry_point("make_plan")
    g.add_conditional_edges("make_plan", lambda s: "make_plan" if s["errors"] and s["replans"] < 2 and llm.remaining() > 4 else "execute"); g.add_edge("execute", END)
    return g.compile().invoke({"replans": 0})["plan"]


SINGLE = """ You are one agent handling the whole request alone. Each step returns tool calls or the final work product.
Step JSON: {"calls":[{"tool":"","args":{}}],"final":null}. Final JSON: {"calls":[],"final":{"title":"","sections":[{"heading":"","points":[{"text":"","sources":[]}]}],"open_questions":[],"next_steps":[]}}"""


def single(team, trace):
    from .prompts import GROUND
    tb, llm, hist = team.tb, team.llm, []
    args = {"read_document": ["id", "version"], "read_memory": ["query"], "search_library": ["query", "k"], "read_passages": ["document_id", "query", "k"], "read_unit": ["unit_id", "document_id"], "follow_citations": ["document_id"]}
    cat = {k: {"does": v, "args": args[k]} for k, v in tb.catalog().items() if k in args}
    for step in range(5):
        r = llm.json(GROUND + SINGLE, {"request": team.req, "records": team.ctx["versions"], "steps_left": min(5 - step, llm.remaining()), "steps_so_far": hist, **({"note": "This is your last step. Return the final work product now."} if step == 4 or llm.remaining() == 1 else {})}, "agent_step", 1700, tools=None if step == 4 or llm.remaining() == 1 else cat)
        if r.get("final"): team.out["draft"] = r["final"]; return
        res = [{"tool": c.get("tool"), "result": json.dumps(tb.try_call(c.get("tool"), **(c.get("args") or {})), ensure_ascii=False)[:2600]} for c in (r.get("calls") or [])[:4]]
        hist = (hist + res)[-5:]
    trace("stop", reason="step limit reached without a final answer")


def run(approach, tb, llm, request, ctx, trace, lessons=()):
    team = Team(tb, llm, request, ctx, trace); t0 = time.time(); plan = None
    try:
        if approach == "single": single(team, trace)
        elif approach == "adaptive": plan = adaptive(team, trace, lessons)
        else:
            chain = ["memory", "doc_intel", "research", "case_profile"]
            tasks = [{"id": c, "capability": c, "depends_on": ([chain[i - 1]] if i and approach == "sequential" else [])} for i, c in enumerate(chain)]
            tasks.append({"id": "draft", "capability": "draft", "depends_on": [chain[-1]] if approach == "sequential" else chain}); plan = {"tasks": tasks}
            if approach == "sequential": tasks[-1]["depends_on"] = chain
            trace("plan", tasks=tasks, fixed=True); _waves(team, tasks, trace)
    except BudgetExceeded as e: trace("stop", reason=str(e))
    final = next((o for o in reversed(list(team.out.values())) if isinstance(o, dict) and "sections" in o), None)
    return {"approach": approach, "final": final, "plan": plan, "outputs": team.out, "seconds": round(time.time() - t0, 2)}
