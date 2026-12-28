"""SQLite state: versioned documents and memory, actions, effect ledger, audit and traces.

The store has no notion of 'who is asking'; every agent-facing read goes through tools.Toolbox, which applies policy.
"""
from __future__ import annotations
import hashlib, json, sqlite3, threading, time
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(seq INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT, version TEXT, org TEXT, matter TEXT,
  kind TEXT, visibility TEXT, text TEXT, sha TEXT, supersedes TEXT, delivered_at TEXT, UNIQUE(doc_id,version,org));
CREATE TABLE IF NOT EXISTS memory(mem_id TEXT, version INTEGER, key TEXT, value TEXT, kind TEXT, org TEXT, matter TEXT,
  visibility TEXT, source_id TEXT, source_version TEXT, quote TEXT, status TEXT, reason TEXT, created_at TEXT, PRIMARY KEY(mem_id,version));
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, org TEXT, matter TEXT, visibility TEXT, title TEXT, owner TEXT, due TEXT,
  status TEXT, source TEXT, depends_on TEXT, priority TEXT);
CREATE TABLE IF NOT EXISTS calendar(id TEXT PRIMARY KEY, org TEXT, matter TEXT, visibility TEXT, title TEXT, owner TEXT, at TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, org TEXT, matter TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS artifacts(id TEXT, version INTEGER, org TEXT, matter TEXT, visibility TEXT, kind TEXT, content TEXT,
  depends_on TEXT, status TEXT, created_at TEXT, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, approver TEXT, matter TEXT, action_id TEXT, intent TEXT, payload TEXT,
  sources TEXT, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, matter TEXT, org TEXT, visibility TEXT, intent TEXT, operation TEXT, payload TEXT,
  sources TEXT, owner TEXT, due TEXT, priority TEXT, depends_on TEXT, reason TEXT, status TEXT, origin TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS ledger(action_id TEXT PRIMARY KEY, payload_sha TEXT, operation TEXT, approval_id TEXT, actor TEXT,
  effects INTEGER, committed_at TEXT);
CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, actor TEXT, action TEXT, target TEXT, decision TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS trace(seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, ts TEXT, type TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, kind TEXT, actor TEXT, matter TEXT, request TEXT, strategy TEXT, status TEXT,
  result TEXT, usage TEXT, created_at TEXT, finished_at TEXT);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def canonical(v) -> str:
    return json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(v) -> str:
    return hashlib.sha256((v if isinstance(v, str) else canonical(v)).encode("utf-8")).hexdigest()


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def q(self, sql, *a) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, a).fetchall()]

    def one(self, sql, *a):
        r = self.q(sql, *a)
        return r[0] if r else None

    def x(self, sql, *a):
        with self.lock:
            return self.db.execute(sql, a)

    def insert(self, table, **row):
        self.x(f"INSERT INTO {table}({','.join(row)}) VALUES({','.join('?' * len(row))})", *row.values())

    def get(self, k, default=None):
        r = self.one("SELECT v FROM kv WHERE k=?", k)
        return json.loads(r["v"]) if r else default

    def set(self, k, v):
        self.x("INSERT INTO kv VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, json.dumps(v, ensure_ascii=False))

    # documents
    def add_document(self, doc_id, text, matter, org, version="v1", kind="document", visibility="matter_shared", supersedes=None, at=None):
        if self.one("SELECT 1 FROM documents WHERE doc_id=? AND version=? AND org=?", doc_id, version, org):
            return False
        self.insert("documents", doc_id=doc_id, version=version, org=org, matter=matter, kind=kind, visibility=visibility,
                    text=text, sha=sha(text), supersedes=supersedes, delivered_at=at or now())
        return True

    # memory: append-only versions; the newest version of a mem_id is its current state
    def memory_current(self, org=None, matter=None, status="active"):
        rows = self.q("SELECT m.* FROM memory m JOIN (SELECT mem_id,MAX(version) v FROM memory GROUP BY mem_id) c "
                      "ON m.mem_id=c.mem_id AND m.version=c.v")
        return [r for r in rows if (org is None or r["org"] == org) and (matter is None or r["matter"] == matter)
                and (status is None or r["status"] == status)]

    def memory_put(self, key, value, org, matter, kind="fact", visibility="matter_shared", source_id=None, source_version=None,
                   quote=None, status="active", reason=None):
        mem_id = f"{matter}:{visibility}:{kind}:{key}"
        with self.lock:
            cur = self.one("SELECT * FROM memory WHERE mem_id=? ORDER BY version DESC LIMIT 1", mem_id)
            val = value if isinstance(value, str) else canonical(value)
            if cur and cur["value"] == val and cur["status"] == status and cur["source_id"] == source_id and cur["source_version"] == source_version:
                return {"mem_id": mem_id, "version": cur["version"], "changed": False}
            v = (cur["version"] if cur else 0) + 1
            self.insert("memory", mem_id=mem_id, version=v, key=key, value=val, kind=kind, org=org, matter=matter, visibility=visibility,
                        source_id=source_id, source_version=source_version, quote=quote, status=status, reason=reason, created_at=now())
            return {"mem_id": mem_id, "version": v, "changed": True}

    def memory_delete(self, mem_id, reason):
        """Tombstone: content of every version is erased, and the tombstone stops a later re-extraction from resurrecting it."""
        with self.lock:
            cur = self.one("SELECT * FROM memory WHERE mem_id=? ORDER BY version DESC LIMIT 1", mem_id)
            if not cur or cur["status"] == "deleted":
                return False
            digest = sha(cur["value"])
            self.x("UPDATE memory SET value='[deleted]', quote=NULL WHERE mem_id=?", mem_id)
            row = {**cur, "version": cur["version"] + 1, "value": "[deleted]", "quote": None, "status": "deleted",
                   "reason": f"{reason} | sha256={digest}", "created_at": now()}
            self.insert("memory", **row)
            return True

    def is_tombstoned(self, mem_id, value):
        cur = self.one("SELECT * FROM memory WHERE mem_id=? ORDER BY version DESC LIMIT 1", mem_id)
        return bool(cur and cur["status"] == "deleted" and sha(value if isinstance(value, str) else canonical(value)) in (cur["reason"] or ""))

    # artifacts
    def artifact_put(self, id, content, org, matter, visibility="team_internal", kind="note", depends_on=(), status="current"):
        cur = self.one("SELECT MAX(version) v FROM artifacts WHERE id=?", id)
        v = (cur["v"] or 0) + 1
        self.insert("artifacts", id=id, version=v, org=org, matter=matter, visibility=visibility, kind=kind,
                    content=content if isinstance(content, str) else canonical(content), depends_on=canonical(list(depends_on)),
                    status=status, created_at=now())
        return v

    def artifacts_current(self):
        return self.q("SELECT a.* FROM artifacts a JOIN (SELECT id,MAX(version) v FROM artifacts GROUP BY id) c ON a.id=c.id AND a.version=c.v")

    # logs
    def audit(self, actor, action, target, decision, reason=""):
        self.insert("audit", at=now(), actor=actor, action=action, target=str(target), decision=decision, reason=reason)

    def trace(self, run_id, type, **data):
        self.insert("trace", run_id=run_id, ts=now(), type=type, data=json.dumps(data, ensure_ascii=False, default=str))

    def trace_of(self, run_id):
        return [{"seq": r["seq"], "ts": r["ts"], "type": r["type"], **json.loads(r["data"])}
                for r in self.q("SELECT * FROM trace WHERE run_id=? ORDER BY seq", run_id)]
