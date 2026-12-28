"""Task 3: three investigation strategies over the same tools, each with verification inside it.

single_pass  : one retrieval, one reasoning call, deterministic quote check.
iterative    : issue decomposition -> per-issue retrieval -> findings -> gap-driven follow-up retrieval -> revision.
adversarial  : seed/lead + citation following + role-filtered passages -> findings -> independent challenger on NEW contrary evidence.
"""
from __future__ import annotations
import re, time
from concurrent.futures import ThreadPoolExecutor
from .prompts import get as prompt

STRATEGIES = ("single_pass", "iterative", "adversarial")


class Evidence:
    """Numbered passages. The model can cite only an id that exists, and every id maps to an exact source span."""
    def __init__(self): self.p, self.seen = {}, set()

    def add(self, items, via):
        new = []
        for x in items:
            key = (x["document_id"], x["source_version"], x["start"])
            if key in self.seen: continue
            self.seen.add(key); pid = f"P{len(self.p) + 1}"; self.p[pid] = {**x, "via": via}; new.append(pid)
        return new

    def view(self, ids=None, limit=1500):
        return [{"pid": k, "case": v["title"], "text": v["text"][:limit]} for k, v in self.p.items() if ids is None or k in ids]


def check_quotes(out, ev, clients):
    """Verifier: a supported claim must carry a quote that really occurs in the cited passage or client record."""
    n = lambda t: re.sub(r"[^a-z0-9]+", " ", str(t).lower()).strip(); report = []
    for c in out.get("claims") or []:
        good = []
        for e in c.get("evidence") or []:
            src = ev.p.get(e.get("pid"), {}).get("text") or clients.get(e.get("pid"))
            q = n(e.get("quote", "")); ok = bool(src and len(q) > 12 and all(n(part) in n(src) for part in re.split(r"\.\.\.|…", e.get("quote", "")) if n(part)))
            good.append(ok)
        if c.get("status") == "supported" and not any(good):
            c["status"] = "uncertain"; c["downgraded"] = "no verifiable quote"
        report.append({"claim": c.get("text"), "quotes_checked": len(good), "valid": sum(good), "status": c.get("status")})
    return report


def client_context(tb, versions):
    out = {}
    for v in versions:
        i, ver = v.split(":"); r = tb.try_call("read_document", id=i, version=ver)
        if "error" not in r: out[v] = r["text"]
    return out


def investigate(tb, llm, q, strategy="adversarial", profile="plain", trace=lambda t, **k: None, memory=None, max_rounds=1, verifier=True):
    t0 = time.time(); ev = Evidence(); question = q["question"]; missing_auth = []
    clients = client_context(tb, q.get("context_versions", []))
    # Party assertions only; the full synthetic headers are dropped to save context.
    client_view = {k: re.sub(r"\s+", " ", re.sub(r"SYNTHETIC ASSESSMENT[^.]*\.[^.]*\.[^.]*\.", "", v))[:1700] for k, v in clients.items()}
    offered = q.get("offered_passage"); op = None
    if offered:
        from . import corpus
        full = corpus.judgments()[offered["document_id"]]
        op = ev.add([{**offered, "title": full["title"], "text": full["text"][offered["start"]:offered["end"]]}], "offered by requester (unchecked)")[0]
    body = lambda ids=None, lim=1500: {"question": question, "offered_passage": op, "client_records": client_view, "matter_memory": memory or {}, "passages": ev.view(ids, lim)}

    def lib(query, k, via):
        r = tb.try_call("search_library", query=query, profile=profile, k=k)
        if isinstance(r, dict): trace("recover", tool="search_library", reason=r["error"]); return []
        return ev.add(r, via)

    if strategy == "single_pass":
        lib(question, 4, "question search")
        out = llm.json(prompt("investigate"), body(), "investigate", 1800); changes, stop = [], "single pass by design"
    elif strategy == "iterative":
        plan = llm.json(prompt("research_plan"), {"question": question}, "research_plan", 500); trace("plan", issues=plan.get("issues"), queries=plan.get("queries"))
        for x in ([y if isinstance(y, dict) else {"query": str(y)} for y in plan.get("queries") or [] if y] or [{"query": question}])[:4]:
            hits = tb.try_call("search_library", query=x["query"], profile=profile, k=2)
            for d in {h["document_id"] for h in hits} if isinstance(hits, list) else []:
                ev.add(tb.try_call("read_passages", document_id=d, query=x["query"], k=1), x["query"])
        out = llm.json(prompt("investigate"), body(None, 1100), "investigate", 1500); changes, stop = [], "no further queries requested"
        fq = (out.get("follow_up_queries") or [])[:2]
        if fq and llm.remaining() > 0 and max_rounds:
            new = [p for x in fq for p in lib(x if isinstance(x, str) else x.get("query", ""), 1, "follow-up")]
            trace("replan", reason="gaps named by first findings", queries=fq, new_passages=new)
            if new:
                rev = llm.json(prompt("investigate"), {**body(set(new) | cited(out), 1100), "earlier_findings": slim(out)}, "revise", 1500)
                changes = [{"what": "revised after follow-up retrieval", "because": ",".join(new)}]; out = rev; stop = "round limit"
            else: stop = "follow-up retrieval returned nothing new"
    else:
        docs = list(q.get("seed_document_ids") or [])
        hits = tb.try_call("search_library", query=question, profile=profile, k=5); hits = hits if isinstance(hits, list) else []
        docs += [d for d in dict.fromkeys(h["document_id"] for h in hits) if d not in docs][:max(1, 2 - len(docs))]
        trace("plan", issues=["does the authority state the proposition", "what limits it", "what would the matter need"], leads=docs)
        first = ev.add([p for d in docs for p in tb.try_call("read_passages", document_id=d, query=question, k=2)], "lead / top hit")
        out = llm.json(prompt("investigate"), body(None, 1200), "investigate", 1500); trace("finding", round=1, claims=len(out.get("claims") or []), position=out.get("position"))
        nxt = {}
        against = " ".join([str(out.get("competing") or "")] + [x if isinstance(x, str) else x.get("query", "") for x in (out.get("follow_up_queries") or [])[:2]])[:500] or question
        counter = tb.try_call("search_library", query=against, profile=profile, k=4)  # derived from the agent's own strongest counter-case
        for d in docs:
            r = tb.try_call("follow_citations", document_id=d)
            if "error" in r: trace("recover", tool="follow_citations", reason=r["error"]); continue
            for x in r["resolved"]: nxt.setdefault(x["document_id"], f"cited by {d} as {x['cited_as']}")
            missing_auth += [m["cited_as"] for m in r["unresolved"]]
        for h in counter if isinstance(counter, list) else []: nxt.setdefault(h["document_id"], "contrary-authority search")
        new = []
        for d, via in [x for x in nxt.items() if x[0] not in docs][:3]:
            new += ev.add(tb.try_call("read_passages", document_id=d, query=question + " " + against, k=2), via)
        trace("replan", reason="authorities behind the lead, plus a deliberate search against it", followed=nxt, new_passages=new, unresolved=missing_auth[:8])
        changes, stop = [], "no new evidence, so a challenge would only reword"
        if new and llm.remaining() > 0 and max_rounds:
            out = llm.json(prompt("challenge"), {**body(set(new) | cited(out), 1100), "new_passages": new, "draft": slim(out)}, "challenge", 1900)
            changes, stop = out.get("changes") or [], out.get("stop_reason") or "challenge complete"
    checks = check_quotes(out, ev, clients) if verifier else []
    trace("verification", checks=checks, enabled=verifier); trace("stop", reason=stop, rounds=llm.usage["model_calls"])
    return {**out, "strategy": strategy, "profile": profile, "passages": ev.p, "changes": changes, "stop_reason": stop, "unresolved_authorities": sorted(set(missing_auth))[:10], "verification": checks, "seconds": round(time.time() - t0, 2)}


def cited(out): return {e.get("pid") for c in out.get("claims") or [] for e in c.get("evidence") or []}
def slim(out): return {k: out.get(k) for k in ("claims", "position", "competing", "qualifications", "offered_passage_supports_claim", "missing_evidence")}
