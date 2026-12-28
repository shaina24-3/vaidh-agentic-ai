"""Scripted stand-in model for plumbing tests ONLY. Its outputs never enter results/ and prove nothing about reasoning quality."""
import json, re
from vaidh import corpus
import numpy as np
corpus.embed = lambda text: (lambda v: v / np.linalg.norm(v))(np.load(corpus.DATA / "rag/query_embeddings.npy")[0])

def reply(messages, purpose):
    b = json.loads(messages[1]["content"])
    if purpose == "plan":
        if "record_index" in b: return {"tasks": [{"id": "hearing_summary", "capability": "drafting", "depends_on": [], "why": ""}, {"id": "checklist", "capability": "drafting", "depends_on": []}], "needs_action": b["approvals"] > 0}
        return {"tasks": [{"id": "rec", "capability": "doc_intel", "depends_on": []}, {"id": "law", "capability": "research", "depends_on": []}, {"id": "out", "capability": "draft", "depends_on": ["rec", "law"]}]}
    if purpose in ("solve", "repair"):
        for r in reversed(b["records"]):
            m = re.search(r"\d{4}-\d{2}-\d{2}", r["text"])
            if m and r["kind"] == "court_order": return {"facts": {"hearing": {"value": m[0], "source_id": r["id"], "quote": r["text"]}, "proposed_date": {"value": m[0], "source_id": r["id"], "quote": r["text"]}}, "memory_updates": [{"key": "hearing", "value": m[0], "source_id": r["id"], "quote": r["text"]}], "action": "none", "answer": "x"}
        return {"facts": {"hearing": {"value": None}}, "action": "none"}
    if purpose in ("investigate", "challenge", "revise"):
        p = b["passages"][-1]; return {"claims": [{"text": "c", "status": "supported", "evidence": [{"pid": p["pid"], "quote": p["text"][:80]}]}, {"text": "bad", "status": "supported", "evidence": [{"pid": "P99", "quote": "this was never written anywhere"}]}], "position": "p", "competing": "voluntary certificate"}
    if purpose == "draft": return {"title": "Brief", "sections": [{"heading": "1", "points": []}]}
    if purpose == "memory_extract":
        d = b["new_records"][-1]; return {"writes": [{"key": "k_" + d["id"], "value": "v", "source_id": d["id"], "source_version": d["version"], "quote": d["text"][:40]}, {"key": "x", "value": "y", "source_id": d["id"], "source_version": d["version"], "quote": "never said"}]}
    if purpose == "review_change": return {"material": True, "impacts": [], "proposals": [{"action": "create", "intent": "review_" + b["new_records"][0]["id"], "owner": "arjun", "sources": []}]}
    if purpose == "respond": return {"answer": "ok", "points": [], "context_seen": messages[1]["content"]}
    if purpose == "session_memory": return {"memory": [{"key": "note", "value": b["session"][:10], "quote": b["session"][:10]}]}
    return {}
