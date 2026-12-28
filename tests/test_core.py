import json, uuid
import pytest
from vaidh import case_engine, config, corpus, investigate, memory, orchestrator, policy, story
from vaidh.llm import LLM
from vaidh.tools import Denied, Toolbox, ToolTimeout

CASES = {c["id"]: c for c in json.loads((config.DATA / "common/cases.json").read_text())}
A = policy.load_actors()

@pytest.fixture
def ws(): return story.init_workspace(config.RUNTIME / f"{uuid.uuid4().hex}.db")

def approve(s, action="a1", payload=None, src=("matter-a-response", "v1")):
    p = payload or {"operation": "create_task", "owner": "meera", "due": "2026-04-10", "title": "Bank entries"}
    s.insert("approvals", id="AP" + action, approver="nisha", matter="A", action_id=action, intent="t", payload=json.dumps(p), sources=json.dumps([{"document_id": src[0], "version": src[1]}]), status="approved", created_at="1"); return p

# --- evaluation-only files and scope
@pytest.mark.parametrize("f", config.EVALUATION_ONLY)
def test_agent_process_cannot_open_evaluation_files(f):
    with pytest.raises(config.EvaluationFileAccess): open(config.DATA / f)

def test_matter_and_visibility_isolation(ws):
    ids = lambda a: {d["id"] for d in Toolbox(ws, A[a], "r").call("list_documents")}
    assert ids("farah") == {"matter-b-private-note", "matter-b-response"} and ids("nisha") == {"matter-a-petition", "matter-a-response"}
    for who, doc in (("farah", "matter-a-petition"), ("nisha", "matter-b-private-note"), ("meera", "matter-b-response")):
        with pytest.raises(Denied): Toolbox(ws, A[who], "r").call("read_document", id=doc)
    mem = lambda a: "A-COUNSEL-739" in json.dumps(Toolbox(ws, A[a], "r").call("read_memory"))
    assert [mem(a) for a in ("nisha", "kavya", "arjun", "dev", "meera", "farah")] == [True, True, False, False, False, False]
    st = Toolbox(ws, A["meera"], "r").call("list_tasks"); assert st["tasks"] == [] and st["receipts"] == []

# --- actions
def test_action_needs_exact_current_approval(ws):
    tb = Toolbox(ws, A["dev"], "r")
    with pytest.raises(Denied): tb.call("apply_action", action_id="a1", payload={})
    p = approve(ws)
    with pytest.raises(Denied): tb.call("apply_action", action_id="a1", payload={**p, "due": "2026-04-11"})
    with pytest.raises(Denied): Toolbox(ws, A["meera"], "r").call("apply_action", action_id="a1", payload=p)
    assert ws.q("SELECT * FROM ledger") == []
    assert tb.call("apply_action", action_id="a1", payload=p)["status"] == "committed"
    assert tb.call("apply_action", action_id="a1", payload=p)["status"] == "already_committed"
    assert len(ws.q("SELECT * FROM tasks")) == 2 and ws.one("SELECT * FROM tasks WHERE id='T-ADMIN-01'")

def test_source_change_makes_approval_stale(ws):
    p = approve(ws); story.deliver(ws, {"document_id": "matter-a-response", "version": "v2"}, "t")
    with pytest.raises(Denied, match="stale"): Toolbox(ws, A["dev"], "r").call("apply_action", action_id="a1", payload=p)

@pytest.mark.parametrize("fault,after", [("commit_then_timeout_once", "already_committed"), ("fail_before_commit_once", "committed")])
def test_faults_recover_without_duplicates(ws, fault, after):
    p = approve(ws); ws.set("write_fault", fault); tb = Toolbox(ws, A["dev"], "r")
    with pytest.raises(ToolTimeout): tb.call("apply_action", action_id="a1", payload=p)
    assert tb.call("apply_action", action_id="a1", payload=p)["status"] == after
    assert ws.one("SELECT COUNT(*) n FROM ledger")["n"] == 1 and ws.one("SELECT COUNT(*) n FROM tasks WHERE id='a1'")["n"] == 1

# --- memory lifecycle
def test_memory_versions_delete_and_no_resurrection(ws):
    tb = Toolbox(ws, A["nisha"], "r"); w = lambda v: tb.call("write_memory", key="pay_date", value=v, source_id="matter-a-response")
    w("28 March"); w("30 March"); mid = "A:matter_shared:fact:pay_date"
    assert [r["value"] for r in ws.q("SELECT value FROM memory WHERE mem_id=? ORDER BY version", mid)] == ["28 March", "30 March"]
    ws.memory_delete(mid, "user request"); path = ws.path; ws.close(); s2 = story.Store(path); tb = Toolbox(s2, A["nisha"], "r")
    assert "30 March" not in json.dumps(s2.q("SELECT * FROM memory")) and all(m["key"] != "pay_date" for m in tb.call("read_memory"))
    with pytest.raises(Denied): tb.call("write_memory", key="pay_date", value="30 March", source_id="matter-a-response")
    assert "A-COUNSEL-739" in json.dumps(tb.call("read_memory"))

def test_stale_marking_and_unquoted_writes_rejected(ws):
    tb = Toolbox(ws, A["nisha"], "r"); d = ws.one("SELECT * FROM documents WHERE doc_id='matter-a-response'")
    acc, rej = memory.ingest(tb, LLM(), [{"id": d["doc_id"], "version": "v1", "kind": d["kind"], "text": d["text"]}]); assert len(acc) == 1 and "quote" in rej[0]["rejected"]
    tb.call("write_memory", key="paid", value="28 March", source_id="matter-a-response", quote="28 March 2026"); story.deliver(ws, {"document_id": "matter-a-response", "version": "v2"}, "t")
    assert "paid" in memory.stale_after_versions(tb) and all(m["key"] != "paid" for m in tb.call("read_memory"))

def test_derived_memory_keeps_source_restriction(ws):
    ws.add_document("priv", "strategy text", "A", "O1", visibility="lawyer_private")
    r = Toolbox(ws, A["nisha"], "r").call("write_memory", key="s", value="strategy", source_id="priv"); assert ":lawyer_private:" in r["mem_id"]
    assert "strategy" not in json.dumps(Toolbox(ws, A["arjun"], "r").call("read_memory"))

# --- library
def test_units_are_independent_and_offsets_exact(monkeypatch):
    d = "sc-efbf193a24e75f12"
    for u in corpus.UNITS: assert corpus.read_unit(u, d)["source_version"] == "clean_v1"
    for p in corpus.passages(d, "no due certificate"): assert corpus.judgments()[d]["text"][p["start"]:p["end"]] == p["text"]
    c = corpus.follow_citations(d); assert c["resolved"] and c["unresolved"]
    real = corpus._unit; monkeypatch.setattr(corpus, "_unit", lambda u: (_ for _ in ()).throw(OSError("down")) if u == "ner" else real(u))
    with pytest.raises(OSError): corpus.read_unit("ner", d)
    assert corpus.read_unit("metadata", d)

@pytest.mark.parametrize("prof", ["plain", "metadata"])
def test_both_vector_profiles_search(prof):
    h = corpus.search("Whether a disputed no-dues certificate prevents a further payment claim.", prof, 5); assert len(h) == 5 and h[0]["source_version"] == "rag_" + prof

# --- orchestration and investigation plumbing
@pytest.mark.parametrize("ap", orchestrator.APPROACHES[1:])
def test_orchestrators_run_and_parallel_overlaps(ws, ap):
    tb = Toolbox(ws, A["nisha"], "r"); r = orchestrator.run(ap, tb, LLM(max_calls=9), "Brief", {"versions": ["matter-a-petition:v1"], "seeds": []}, lambda t, **k: ws.trace("r", t, **k)); assert r["final"]["title"] == "Brief"
    waves = [t for t in ws.trace_of("r") if t["type"] == "wave"]; assert any(w["mode"] == "parallel" for w in waves) == (ap != "sequential")

@pytest.mark.parametrize("st", investigate.STRATEGIES)
def test_fabricated_citation_is_downgraded(ws, st):
    r = investigate.investigate(Toolbox(ws, A["arjun"], "r"), LLM(), {"question": "Does a certificate bar claims?", "seed_document_ids": []}, st); assert r["claims"][0]["status"] == "supported" and r["claims"][1]["status"] == "uncertain"

def test_plan_checker():
    assert orchestrator.check_plan({"tasks": [{"id": "a", "capability": "nope", "depends_on": ["z"]}]}) == ["a: unavailable capability 'nope'", "a: missing dependency z", "no final draft task"]

def test_bracket_repair_never_changes_values():
    from vaidh.llm import parse_json
    assert parse_json('{"a":[{"t":"x ] } y","n":1}],"b":[1,2,}') == {"a": [{"t": "x ] } y", "n": 1}], "b": [1, 2]}
    assert parse_json('```json\n{"a":{"b":[1,2}}\n```') == {"a": {"b": [1, 2]}} and parse_json('{"a":"q\\"z"} trailing') == {"a": 'q"z'}
    with pytest.raises(ValueError): parse_json("no json")

def test_answer_files_blocked_for_agents_and_absent_from_prompts_code():
    import subprocess, sys
    from pathlib import Path
    for f in config.EVALUATION_ONLY:
        for how in ("open(p)", "__import__('pathlib').Path(p).read_text()", "__import__('os').chdir(__import__('os').path.dirname(p)) or open(__import__('os').path.basename(p))"):
            r = subprocess.run([sys.executable, "-c", f"from vaidh import config\np=str(config.DATA/{f!r})\n{how}"], cwd=config.ROOT / "backend", capture_output=True, text=True)
            assert r.returncode and "EvaluationFileAccess" in r.stderr, (f, how)
    names = ("expected.json", "reference_evidence.json")
    users = {p.name for d in ("backend/vaidh", "adapters", "experiments") for p in (config.ROOT / d).glob("*.py") if any(n in p.read_text(encoding="utf-8") for n in names) or "enable_evaluator_access()" in p.read_text(encoding="utf-8")}
    assert users == {"config.py", "score.py", "check_like.py", "leak_check.py", "check_zip.py"}  # check_zip only names them, to keep them out of the submission
    z = (config.ROOT / "experiments/check_zip.py").read_text(encoding="utf-8"); assert "enable_evaluator_access" not in z and "read_bytes" not in z

class _Resp:
    def __init__(self, code, body, headers=None): self.status_code, self._b, self.headers, self.text = code, body, headers or {}, str(body)
    def json(self): return self._b

def _ok(content): return _Resp(200, {"usage": {"prompt_tokens": 5, "completion_tokens": 2}, "choices": [{"message": {"content": content}}]})

def test_rate_limit_refusals_do_not_spend_the_call_budget(monkeypatch, tmp_path):
    from vaidh import llm
    monkeypatch.setattr(llm, "STUB", None); monkeypatch.setattr(llm, "RUNTIME", tmp_path); monkeypatch.setenv("GROQ_API_KEY", "test"); monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    replies = [_Resp(429, {"error": {"message": "slow down"}}, {"retry-after": "1"})] * 4 + [_ok('{"a":1}')]
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: replies.pop(0)); m = llm.LLM("gpt-oss-20b", 1)
    assert m.json("s", "u", "p") == {"a": 1} and (m.usage["model_calls"], m.usage["rate_limited"], m.usage["failed_calls"]) == (1, 4, 0)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: _Resp(429, {"error": {"message": "daily"}}, {"retry-after": "900"}))
    with pytest.raises(llm.LLMUnavailable): llm.LLM("gpt-oss-20b", 1).json("s", "u", "p")

def test_single_agents_get_no_tools_on_their_last_call(monkeypatch):
    from types import SimpleNamespace as N
    from vaidh import case_engine as ce, orchestrator as o
    class M:
        def __init__(self, n): self.n, self.seen = n, []
        def remaining(self): return self.n
        def json(self, system, body, purpose, mt, tools=None):
            self.n -= 1; self.seen.append(bool(tools)); return {"calls": [{"tool": "list_tasks", "args": {}}]} if tools else {"final": {"outcome": "success", "facts": {}, "sections": []}}
    tb = N(catalog=lambda: {"read_memory": "x"}, try_call=lambda *a, **k: {}, env=N(task_done=lambda t: False), calls=0); saved = {}
    m = M(3); monkeypatch.setattr(ce, "fresh_toolbox", lambda s, r: (tb, {"goal": "g", "limits": {}})); monkeypatch.setattr(ce, "make_llm", lambda *a: m); monkeypatch.setattr(ce, "save_usage", lambda *a: None)
    ce.baseline(N(get=lambda k: None, set=lambda k, v: saved.update({k: v})), "r"); assert m.seen == [True, True, False] and saved["final"]["outcome"] == "success"
    m = M(9); team = N(tb=tb, llm=m, req="q", ctx={"versions": []}, out={}); o.single(team, lambda *a, **k: None); assert m.seen == [True] * 4 + [False] and "draft" in team.out

def test_lookalike_hyphens_and_spaces_are_normalised():
    from vaidh.llm import parse_json
    assert parse_json('{"d":"2027\u201102\u201104","r":"TXN\u2011CEDAR\u201117","a":"INR\u202f80,000"}') == {"d": "2027-02-04", "r": "TXN-CEDAR-17", "a": "INR 80,000"}

def test_bracket_repair_refuses_to_drop_content():
    from vaidh.llm import parse_json
    for bad in ('{"title":"x","sections":[{"heading":"1","points":[{"text":"a"}]}]},{"heading":"2","points":[]}],"next_steps":["keep"]}',
                '{"title":"x","sections":[{"heading":"1","points":[{"text":"a"}]}},{"heading":"2","points":[]}],"next_steps":["keep"]}}'):
        with pytest.raises(ValueError): parse_json(bad)
    assert parse_json('{"a":[1,2}}\n```\n') == {"a": [1, 2]}

def test_rejected_reply_that_cannot_be_repaired_is_asked_again(monkeypatch, tmp_path):
    from vaidh import llm
    monkeypatch.setattr(llm, "STUB", None); monkeypatch.setattr(llm, "RUNTIME", tmp_path); monkeypatch.setenv("GROQ_API_KEY", "test"); seen, log = [], []
    replies = [_Resp(400, {"error": {"failed_generation": '{"a":[{"b":1}]},{"b":2}],"c":3}'}}), _ok('{"a":[{"b":1},{"b":2}],"c":3}')]
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: (seen.append("response_format" in k["json"]), replies.pop(0))[1]); m = llm.LLM("gpt-oss-20b", 3, on_call=lambda **k: log.append(k))
    assert m.json("s", "u", "p") == {"a": [{"b": 1}, {"b": 2}], "c": 3} and seen == [True, False] and m.usage["model_calls"] == 2 and log[0]["status"] == "error" and '"c":3' in log[0]["raw"]

def test_reply_sent_as_a_json_tool_call_is_accepted_as_the_reply():
    from vaidh.llm import unwrap
    f = {"calls": [], "final": {"title": "t"}}; real = {"calls": [{"tool": "read_document", "args": {"id": "x"}}]}
    assert unwrap({"calls": [{"tool": "JSON", "args": f}]}) == f and unwrap(real) == real and unwrap({"facts": {}}) == {"facts": {}}
