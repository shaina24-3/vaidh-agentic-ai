"""Public court library: eight independently callable units, two vector profiles, lexical search, citation resolution."""
from __future__ import annotations
import json, math, re, sqlite3, threading
from collections import Counter, defaultdict
from functools import lru_cache
import httpx
import numpy as np
from .config import DATA, RUNTIME

UNITS = {u["unit_id"]: u for u in json.loads((DATA / "units/manifest.json").read_text(encoding="utf-8"))["units"]}
_lock = threading.Lock()
EMBED_URL = "http://127.0.0.1:8099/embed"


def rows(path):
    with open(DATA / path, encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


@lru_cache(1)
def judgments():
    return {j["document_id"]: j for j in rows("documents/judgments.jsonl")}


@lru_cache(1)
def sentences():
    return {s["document_id"]: s["sentences"] for s in rows("documents/sentences.jsonl")}


@lru_cache(None)
def _unit(unit_id):
    return {r["document_id"]: r for r in rows(UNITS[unit_id]["source_file"])}


def read_unit(unit_id, document_id):
    """Each unit loads only its own file, so one missing unit never disables another."""
    if unit_id not in UNITS: raise KeyError(f"unknown unit {unit_id}")
    r = _unit(unit_id).get(document_id)
    if r is None: raise KeyError(f"{unit_id} has no record for {document_id}")
    return {"unit_id": unit_id, "document_id": document_id, "source_version": r["source_version"], "source_text_sha256": r["source_text_sha256"],
            "annotation_status": r["annotation_status"], "data": r["data"]}


@lru_cache(2)
def profile(name):
    vec = np.load(DATA / f"rag/{name}/embeddings.npy", allow_pickle=False)
    return list(rows(f"rag/{name}/chunks.jsonl")), vec / np.linalg.norm(vec, axis=1, keepdims=True)


def _cache():
    db = sqlite3.connect(RUNTIME / "query_embeddings.db", timeout=30, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS q(text TEXT PRIMARY KEY, vec BLOB)")
    return db


@lru_cache(1)
def _encoder():
    from sentence_transformers import SentenceTransformer
    s = json.loads((DATA / "rag/encoder.json").read_text(encoding="utf-8"))
    return SentenceTransformer(s["model_id"], revision=s["compatible_query_encoder_revision"], device="cpu", local_files_only=True)


def encode_local(text):
    with _lock:
        return _encoder().encode(text, normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)


def embed(text):
    """Cached query vector -> shared local encoder service -> in-process encoder."""
    db = _cache()
    r = db.execute("SELECT vec FROM q WHERE text=?", (text,)).fetchone()
    if r: db.close(); return np.frombuffer(r[0], np.float32)
    for i, q in enumerate(rows("rag/query_examples.jsonl")):
        if q["query"] == text: v = np.load(DATA / "rag/query_embeddings.npy")[i].astype(np.float32); break
    else:
        try:
            v = np.array(httpx.post(EMBED_URL, json={"text": text}, timeout=60).raise_for_status().json()["vector"], np.float32)
        except httpx.HTTPError:
            v = encode_local(text)
    v = v / np.linalg.norm(v)
    db.execute("INSERT OR REPLACE INTO q VALUES(?,?)", (text, v.tobytes())); db.close()
    return v


def search(query, profile_name="plain", k=5, per_doc=2):
    chunks, vec = profile(profile_name)
    score = vec @ embed(query)
    out, seen = [], Counter()
    for i in np.argsort(-score):
        c = chunks[int(i)]
        if seen[c["document_id"]] >= per_doc: continue
        seen[c["document_id"]] += 1
        out.append({"chunk_id": c["chunk_id"], "document_id": c["document_id"], "title": judgments()[c["document_id"]]["title"],
                    "source_version": c["source_version"], "start": c["source_start"], "end": c["source_end"], "text": c["text"], "score": round(float(score[i]), 4)})
        if len(out) == k: break
    return out


STOP = set("the a an of to in and or is was be by for on that this with as at from it its are were which not any has have had been such no he his they their would shall may if but".split())


def tokens(t):
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP and len(w) > 1]


def rank(query, texts):
    """Small BM25 over a supplied list; used to pick passages inside an already-found judgment or client file."""
    docs = [Counter(tokens(t)) for t in texts]
    n = len(docs) or 1; avg = sum(sum(d.values()) for d in docs) / n or 1
    df = Counter(w for d in docs for w in d); q = set(tokens(query)); out = []
    for i, d in enumerate(docs):
        L = sum(d.values())
        out.append((sum(math.log(1 + (n - df[w] + .5) / (df[w] + .5)) * d[w] * 2.2 / (d[w] + 1.2 * (.25 + .75 * L / avg)) for w in q if w in d), i))
    return sorted(out, reverse=True)


ANALYSIS = ("ANALYSIS", "RATIO", "RPC", "PRE_RELIED", "PRE_NOT_RELIED", "RULING", "STA", "ISSUE")


def passages(document_id, query, k=4, use_roles=True, window=1):
    """Exact clean_v1 sentence windows most relevant to the query. The rhetorical-role unit down-weights headings and party arguments."""
    ss = sentences()[document_id]; roles = {}
    if use_roles:
        try: roles = {r["sentence_id"]: r["label"] for r in read_unit("rhetorical_roles", document_id)["data"]}
        except (KeyError, OSError): roles = {}
    text = judgments()[document_id]["text"]; out, used = [], set()
    scored = []
    for s, i in rank(query, [x["text"] for x in ss]):
        lab = roles.get(ss[i]["sentence_id"], "")
        scored.append((s * (0.3 if lab == "PREAMBLE" else 0.75 if lab.startswith("ARG") else 1.0), i, lab))
    for s, i, lab in sorted(scored, reverse=True):
        if s <= 0 or i in used: continue
        a, b = max(0, i - window), min(len(ss) - 1, i + window)
        used.update(range(a, b + 1)); st, en = ss[a]["start"], ss[b]["end"]
        if en - st > 1500: st, en = ss[i]["start"], min(ss[i]["end"], ss[i]["start"] + 1500)
        out.append({"document_id": document_id, "title": judgments()[document_id]["title"], "source_version": "clean_v1", "start": st, "end": en,
                    "text": text[st:en], "role": lab, "score": round(s, 3)})
        if len(out) == k: break
    return out


def _norm(name):
    name = re.sub(r"\bvs?\b\.?|versus", " v ", name.lower())
    return {w for w in re.findall(r"[a-z]{3,}", name)} - {"the", "and", "ltd", "limited", "pvt", "private", "company", "others", "ors", "anr", "union", "india", "state", "chairman"}


@lru_cache(1)
def _titles():
    return [(d, _norm(j["title"])) for d, j in judgments().items()]


def resolve_case(name):
    want = _norm(name or ""); best = (0, None)
    for d, have in _titles():
        inter = len(want & have)
        if inter >= 2: best = max(best, (inter / min(len(want), len(have)), d))
    return best[1] if best[0] >= 0.6 else None


def follow_citations(document_id):
    """Citation unit -> library record. Unresolved authorities are reported as missing, never invented."""
    found, missing = {}, {}
    for c in read_unit("citations", document_id)["data"]:
        name = c.get("case_name") or c.get("text")
        d = resolve_case(c.get("case_name"))
        if d and d != document_id: found[d] = {"document_id": d, "title": judgments()[d]["title"], "cited_as": f'{c.get("case_name")} {c.get("text")}', "evidence": (c.get("evidence_text") or [""])[0][:300]}
        elif not d and name: missing[name] = {"cited_as": f'{c.get("case_name") or ""} {c.get("text")}'.strip(), "status": "not in supplied library"}
    return {"resolved": list(found.values()), "unresolved": list(missing.values())}
