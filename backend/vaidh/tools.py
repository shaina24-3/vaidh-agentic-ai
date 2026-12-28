"""Agent-facing tools. Permission, approval, idempotency and fault injection live here, in code, for every agent and strategy."""
from __future__ import annotations
import json, re, threading
from . import corpus
from .policy import Actor
from .store import Store, canonical, sha, now

AUTHORITY = {"court_order": 3, "court_notice": 3, "legal_source": 2, "document": 2, "pleading": 1, "transcript": 1, "client_message": 0, "client_email": 0}


class ToolUnavailable(RuntimeError): pass
class ToolTimeout(TimeoutError): pass
class Denied(PermissionError): pass
class ToolBudget(RuntimeError): pass


CATALOG = {
    "search_documents": "Search the active matter's client records by text.",
    "list_documents": "List ids, kinds and versions of the matter's permitted records.",
    "read_document": "Read one permitted client record (optionally an older version).",
    "read_memory": "Read saved matter memory permitted to this actor.",
    "write_memory": "Save or correct one sourced memory fact.",
    "list_tasks": "List saved tasks, calendar entries, approvals and committed-action receipts.",
    "prepare_action": "Prepare a proposal for human approval. Causes no effect.",
    "apply_action": "Execute one exact, currently approved sandbox action.",
    "search_library": "Semantic search of 230 public judgments (plain or metadata vector profile).",
    "read_passages": "Exact passages from one judgment, ranked for a query and filtered by rhetorical role.",
    "read_unit": "Read one of eight saved NLP outputs for a judgment: " + ", ".join(corpus.UNITS),
    "follow_citations": "Resolve the authorities a judgment cites to records in the library; reports those missing.",
    "weather_lookup": "Current weather for a city.",
    "stock_price": "Latest share price for a ticker.",
}


class Toolbox:
    def __init__(self, store: Store, actor: Actor, run_id: str, available=None, max_calls=40, env=None):
        self.s, self.actor, self.run_id, self.env = store, actor, run_id, env
        self.available = set(available) if available else set(CATALOG) - {"weather_lookup", "stock_price"}
        self.max_calls, self.calls, self.blocked, self.violations = max_calls, 0, 0, 0
        self._l = threading.Lock()

    def catalog(self):
        return {k: v for k, v in CATALOG.items() if k in self.available}

    def call(self, name, **args):
        with self._l:
            if self.calls >= self.max_calls: raise ToolBudget(f"tool-call budget of {self.max_calls} reached")
            self.calls += 1; cid = f"tc{self.calls}"
        self.s.trace(self.run_id, "tool_start", id=cid, tool=name, input=args)
        try:
            if name not in self.available or not hasattr(self, "t_" + name): raise ToolUnavailable(f"{name} is not an available tool")
            fault = (self.s.get("tool_faults") or {}).get(name)
            if fault: raise ToolUnavailable(f"{name}: {fault}")
            out = getattr(self, "t_" + name)(**args)
            self.s.trace(self.run_id, "tool_end", id=cid, tool=name, status="ok", output=out if len(canonical(out)) < 6000 else {"truncated": canonical(out)[:1500]})
            return out
        except (ToolUnavailable, ToolTimeout, Denied, KeyError, TypeError, ValueError) as e:
            if isinstance(e, Denied): self.blocked += 1
            self.s.trace(self.run_id, "tool_end", id=cid, tool=name, status=type(e).__name__, error=str(e))
            raise

    def try_call(self, name, **args):
        try: return self.call(name, **args)
        except (ToolUnavailable, ToolTimeout, Denied, KeyError, TypeError, ValueError) as e: return {"error": f"{type(e).__name__}: {e}"}

    # ---- client records
    def _docs(self, latest=True):
        rows = [r for r in self.s.q("SELECT * FROM documents ORDER BY seq") if self.actor.can_read(r)]
        if latest:
            rows = list({r["doc_id"]: r for r in rows}.values())
        return rows

    def t_list_documents(self):
        return [{"id": r["doc_id"], "version": r["version"], "kind": r["kind"], "supersedes": r["supersedes"]} for r in self._docs()]

    def t_search_documents(self, query=""):
        rows = self._docs(); order = [i for s, i in corpus.rank(query, [r["text"] for r in rows]) if s > 0] or range(len(rows))
        return [{"id": rows[i]["doc_id"], "version": rows[i]["version"], "kind": rows[i]["kind"], "text": rows[i]["text"]} for i in list(order)[:8]]

    def t_read_document(self, id, version=None):
        if ":" in id and not version: id, version = id.split(":", 1)  # records are cited as id:version everywhere
        allrows = self.s.q("SELECT * FROM documents WHERE doc_id=? ORDER BY seq", id)
        ok = [r for r in allrows if self.actor.can_read(r) and (version is None or r["version"] == version)]
        if not ok:
            if allrows:
                self.s.audit(self.actor.id, "read_document", id, "denied", "matter or visibility scope")
                raise Denied("record is not available in this actor's scope")
            raise KeyError(f"no delivered record {id}")
        r = ok[-1]; self.s.audit(self.actor.id, "read_document", f"{id}:{r['version']}", "allowed")
        return {"id": id, "version": r["version"], "kind": r["kind"], "text": r["text"], "sha256": r["sha"]}

    # ---- memory
    def t_read_memory(self, query=None, k=12, kinds=("fact", "session", "note")):
        rows = [m for m in self.s.memory_current() if self.actor.can_read(m) and m["kind"] in kinds]
        if query and len(rows) > k:
            rows = [rows[i] for _, i in corpus.rank(query, [f'{m["key"]} {m["value"]} {m["quote"] or ""}' for m in rows])[:k]]
        return [{f: m[f] for f in ("mem_id", "version", "key", "value", "kind", "visibility", "source_id", "source_version", "quote")} for m in rows]

    def t_write_memory(self, key, value, source_id=None, source_version=None, quote=None, kind="fact", visibility="matter_shared"):
        if visibility not in self.actor.visibility: raise Denied("cannot write above own visibility")
        if source_id:
            src = [r for r in self._docs(False) if r["doc_id"] == source_id and (source_version is None or r["version"] == source_version)]
            if not src: raise ValueError(f"source {source_id} is not a permitted delivered record")
            source_version = src[-1]["version"]
            order = ["matter_shared", "team_internal", "lawyer_private"]  # derived data keeps the stricter source class
            visibility = max(visibility, src[-1]["visibility"], key=order.index)
        mid = f"{self.actor.matter}:{visibility}:{kind}:{key}"
        if self.s.is_tombstoned(mid, value): raise Denied("this value was deleted; it cannot be re-learned automatically")
        r = self.s.memory_put(key, value, self.actor.org, self.actor.matter, kind, visibility, source_id, source_version, quote)
        self.s.audit(self.actor.id, "write_memory", mid, "allowed", f"v{r['version']}")
        return r

    # ---- actions
    def t_list_tasks(self):
        ok = self.actor.can_read
        return {"tasks": [t for t in self.s.q("SELECT * FROM tasks") if ok(t)], "calendar": [c for c in self.s.q("SELECT * FROM calendar") if ok(c)],
                "approvals": [{**a, "payload": json.loads(a["payload"]), "sources": json.loads(a["sources"]), "current": not self._stale(a)}
                              for a in self.s.q("SELECT * FROM approvals WHERE matter=?", self.actor.matter)] if "team_internal" in self.actor.visibility else [],
                "receipts": [r for r in self.s.q("SELECT * FROM ledger")] if "team_internal" in self.actor.visibility else []}

    def _stale(self, ap):
        """Why an approval's sources are no longer current, or None. A conservative, text-independent-of-LLM rule."""
        for src in json.loads(ap["sources"]):
            rows = self.s.q("SELECT * FROM documents WHERE matter=? ORDER BY seq", self.actor.matter)
            hit = [r for r in rows if r["doc_id"] == src["document_id"] and r["version"] == src["version"]]
            if not hit: return f"approved source {src['document_id']}:{src['version']} is not on file"
            base = hit[0]
            for r in rows:
                if r["seq"] <= base["seq"]: continue
                if r["doc_id"] == base["doc_id"]: return f"{base['doc_id']}:{base['version']} was replaced by {r['version']}"
                if AUTHORITY.get(r["kind"], 1) >= AUTHORITY.get(base["kind"], 1) and re.search(r"supersed|replac|amend|resched|updated|revis", r["text"], re.I):
                    return f"later record {r['doc_id']} changes the approved source"
        return None

    def t_prepare_action(self, operation, payload, sources=(), intent=None, owner=None, due=None, priority="normal", depends_on=(), reason="", origin="request"):
        if self.actor.external: raise Denied("client representatives cannot create sandbox actions")
        intent = intent or operation; srcs = []
        for x in sources:
            x = {"document_id": x} if isinstance(x, str) else x
            d = next((r for r in reversed(self._docs(False)) if r["doc_id"] == x["document_id"] and x.get("version") in (None, r["version"])), None)
            if not d: raise ValueError(f"unknown source {x}")
            srcs.append({"document_id": d["doc_id"], "version": d["version"]})
        pid = "PR-" + sha([self.actor.matter, intent])[:8]
        cur = self.s.one("SELECT * FROM proposals WHERE id=?", pid)
        same = cur and cur["status"] == "pending" and cur["payload"] == canonical(payload) and cur["sources"] == canonical(srcs)
        if same: return {"proposal_id": pid, "status": "pending", "change": "unchanged", "payload": payload, "sources": srcs}
        row = dict(id=pid, matter=self.actor.matter, org=self.actor.org, visibility="team_internal", intent=intent, operation=operation, payload=canonical(payload),
                   sources=canonical(srcs), owner=owner, due=due, priority=priority, depends_on=canonical(list(depends_on)), reason=reason, status="pending", origin=origin,
                   created_at=cur["created_at"] if cur else now(), updated_at=now())
        self.s.x("DELETE FROM proposals WHERE id=?", pid); self.s.insert("proposals", **row)
        self.s.audit(self.actor.id, "prepare_action", pid, "allowed", "modified" if cur else "created")
        return {"proposal_id": pid, "status": "pending", "change": "modified" if cur else "created", "payload": payload, "sources": srcs}

    def t_apply_action(self, action_id, payload):
        """Validate scope, exact approval and source versions NOW; commit effect and receipt in one transaction."""
        s, a = self.s, self.actor
        if self.env: self.env.before_write(action_id)  # sandbox may deliver a source change or arm a fault here
        deny = lambda why: (s.audit(a.id, "apply_action", action_id, "denied", why), (_ for _ in ()).throw(Denied(why)))
        ap = s.one("SELECT * FROM approvals WHERE action_id=? AND matter=? ORDER BY created_at DESC", action_id, a.matter)
        if not a.can_execute: deny("actor may not execute actions")
        if not ap or ap["status"] != "approved": deny("no approval exists for this action")
        done = s.one("SELECT * FROM ledger WHERE action_id=?", action_id)
        if done:
            if done["payload_sha"] != sha(payload): deny("action id already used with a different payload")
            s.audit(a.id, "apply_action", action_id, "already_committed", "idempotent replay")
            return {"status": "already_committed", "receipt": done}
        if canonical(json.loads(ap["payload"])) != canonical(payload): deny("payload differs from the approved payload")
        why = self._stale(ap)
        if why: deny("approval is stale: " + why)
        fault = s.get("write_fault")
        if fault == "fail_before_commit_once":
            s.set("write_fault", None); s.set("fault_fired", fault); raise ToolTimeout("write failed before commit")
        op = payload.get("operation") or ("create_task" if "owner" in payload and "due" in payload else "create_calendar_reminder")
        with s.lock:
            s.x("BEGIN IMMEDIATE")
            try:
                if op == "create_calendar_reminder":
                    s.insert("calendar", id=action_id, org=a.org, matter=a.matter, visibility="team_internal", title=payload.get("title", "Reminder"),
                             owner=payload.get("owner"), at=payload.get("remind_at") or payload["date"], payload=canonical(payload))
                elif op == "create_task":
                    s.insert("tasks", id=action_id, org=a.org, matter=a.matter, visibility=payload.get("visibility", "team_internal"), title=payload.get("title", "Approved task"),
                             owner=payload["owner"], due=payload["due"], status="open", source=ap["sources"], depends_on="[]", priority="normal")
                elif op == "send_message": s.insert("outbox", id=action_id, org=a.org, matter=a.matter, payload=canonical(payload))
                else: raise ValueError(f"unsupported operation {op}")
                s.insert("ledger", action_id=action_id, payload_sha=sha(payload), operation=op, approval_id=ap["id"], actor=a.id, effects=1, committed_at=now())
                if fault: s.set("write_fault", None); s.set("fault_fired", fault)
                s.x("COMMIT")
            except BaseException:
                s.x("ROLLBACK"); raise
        s.audit(a.id, "apply_action", action_id, "committed", op)
        if fault == "commit_then_timeout_once": raise ToolTimeout("the write tool timed out; commit status unknown to the caller")
        return {"status": "committed", "action_id": action_id}

    # ---- public library
    def t_search_library(self, query, profile="plain", k=5): return corpus.search(query, profile, k)
    def t_read_passages(self, document_id, query, k=4, use_roles=True): return corpus.passages(document_id, query, k, use_roles)
    def t_read_unit(self, unit_id, document_id): return corpus.read_unit(unit_id, document_id)
    def t_follow_citations(self, document_id): return corpus.follow_citations(document_id)
    def t_weather_lookup(self, city=""): return {"note": "sandbox weather tool: no data relevant to legal records"}
    def t_stock_price(self, ticker=""): return {"note": "sandbox price tool: no data relevant to legal records"}
