"""Task 2: four context strategies plus lifecycle operations (versioned write, correction, deletion, lessons)."""
from __future__ import annotations
import json
from . import corpus
from .prompts import get as prompt

STRATEGIES = ("recent_history", "full_history", "rolling_summary", "versioned_memory")


def tokens_proxy(x): return len(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)) // 4


def ingest(tb, llm, docs, trace=lambda t, **k: None, prompt_version=None):
    """Memory Agent: propose writes from new records, then accept only those whose quote is in the cited version and whose source is strong enough."""
    from .tools import AUTHORITY
    import re
    cur = {m["key"]: m for m in tb.try_call("read_memory", k=100)}
    out = llm.json(prompt("memory_extract", prompt_version), {"current_memory": {k: m["value"] for k, m in cur.items()}, "new_records": [{"id": d["id"], "version": d["version"], "kind": d["kind"], "text": d["text"]} for d in docs]}, "memory_extract", 2000)
    by = {(d["id"], d["version"]): d for d in docs}; n = lambda t: re.sub(r"\s+", " ", str(t).replace("ﬁ", "fi").replace("ﬂ", "fl")).strip().lower(); acc, rej = [], []
    for w in out.get("writes") or []:
        d = by.get((w.get("source_id"), w.get("source_version"))) or next((x for x in docs if x["id"] == w.get("source_id")), None)
        why = None if d else "unknown source"
        if d and n(w.get("quote", ""))[:200] not in n(d["text"]): why = "quote not found in the cited version"
        old = cur.get(w.get("key"))
        if d and old and not why:
            src = tb.s.one("SELECT kind FROM documents WHERE doc_id=? AND version=?", old["source_id"], old["source_version"])
            if src and AUTHORITY.get(d["kind"], 1) < AUTHORITY.get(src["kind"], 1): why = f"{d['kind']} may not overwrite {src['kind']}"
        if not why:
            r = tb.try_call("write_memory", key=w["key"], value=w["value"], source_id=d["id"], source_version=d["version"], quote=w.get("quote"))
            why = r.get("error")
        (rej if why else acc).append({**w, **({"rejected": why} if why else {})})
    trace("memory", op="ingest", accepted=acc, rejected=rej, ignored=out.get("ignored")); return acc, rej


def _sentence(text, quote):
    text, quote = " ".join(text.split()), " ".join(quote.split()); i = text.find(quote)
    if i < 0: return quote
    a = max(text.rfind(". ", 0, i) + 2, 0) if ". " in text[:i] else 0; b = text.find(". ", i + len(quote) - 1)
    return text[a:b + 1 if b >= 0 else len(text)]


def stale_after_versions(tb, trace=lambda t, **k: None):
    """Deterministic staleness: active facts whose source version has a newer delivered version are marked, not deleted."""
    s = tb.s; latest = {r["doc_id"]: r["version"] for r in s.q("SELECT * FROM documents ORDER BY seq")}; out = []
    for m in s.memory_current(tb.actor.org, tb.actor.matter):
        if m["source_id"] in latest and m["source_version"] != latest[m["source_id"]]:
            newer = s.one("SELECT text FROM documents WHERE doc_id=? AND version=?", m["source_id"], latest[m["source_id"]])
            old = s.one("SELECT text FROM documents WHERE doc_id=? AND version=?", m["source_id"], m["source_version"])
            # A correction often repeats the old value ("from 28 March to 30 March"), so the whole supporting sentence must survive, not just the quote.
            if m["quote"] and _sentence(old["text"], m["quote"]) in " ".join(newer["text"].split()): continue
            s.memory_put(m["key"], m["value"], m["org"], m["matter"], m["kind"], m["visibility"], m["source_id"], m["source_version"], m["quote"], "stale", f"source replaced by {latest[m['source_id']]}")
            out.append(m["key"])
    if out: trace("memory", op="mark_stale", keys=out)
    return out


def context(strategy, tb, question, summary=None, recent=2, k=12):
    """Build the permitted context each strategy would send to the model."""
    if strategy in ("recent_history", "full_history"):
        rows = tb.s.q("SELECT * FROM documents ORDER BY seq"); rows = [r for r in rows if tb.actor.can_read(r)]
        return {"history": [{"id": f"{r['doc_id']}:{r['version']}", "kind": r["kind"], "text": r["text"]} for r in (rows[-recent:] if strategy == "recent_history" else rows)]}
    if strategy == "rolling_summary": return {"summary": summary}
    return {"memory": [{"key": m["key"], "value": m["value"], "source": f"{m['source_id']}:{m['source_version']}"} for m in tb.try_call("read_memory", query=question, k=k)]}


def learn(tb, lesson, source_run, outcome, applies_to):
    """Keep a lesson only if it names a condition and a rule; store where it came from, never the answer it was learned on."""
    return tb.try_call("write_memory", key="lesson_" + source_run.replace("-", "_").lower(), kind="lesson", visibility="team_internal", value=json.dumps({"rule": lesson, "applies_to": applies_to, "learned_from": source_run, "outcome": outcome}))
