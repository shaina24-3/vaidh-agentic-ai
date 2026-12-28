import json
import pytest
from fastapi.testclient import TestClient
from vaidh import api, story
from vaidh.store import now

c = TestClient(api.app); H = lambda a: {"X-Actor": a}
def add_run(rid, who, matter="A"):
    api.S.insert("runs", id=rid, kind="command", actor=who, matter=matter, request="q", strategy="", status="completed", result='{"answer":"A-COUNSEL-739"}', usage="{}", created_at=now(), finished_at=now())

def test_story_is_matter_a_only():
    for who, code in (("nisha", 200), ("arjun", 200), ("farah", 403), ("meera", 403)): assert c.get("/api/story", headers=H(who)).status_code == code
    assert c.post("/api/story/next", headers=H("farah")).status_code == 403

def test_private_run_hidden_from_narrower_access():
    add_run("priv1", "nisha"); add_run("mine", "meera")
    for who, code in (("nisha", 200), ("kavya", 200), ("arjun", 404), ("dev", 404), ("meera", 404), ("farah", 404)):
        assert c.get("/api/runs/priv1", headers=H(who)).status_code == code; assert ("priv1" in {r["id"] for r in c.get("/api/runs", headers=H(who)).json()}) == (code == 200)
        if code == 404: assert c.get(f"/api/runs/priv1/stream?actor_id={who}").status_code == 404
    api.S.set("story_log", [{"event": "E01", "type": "x", "turn": {"run_id": "priv1", "status": "completed", "result": {"answer": "A-COUNSEL-739"}}}])
    assert "739" in c.get("/api/story", headers=H("nisha")).text and "739" not in c.get("/api/story", headers=H("arjun")).text

def test_brief_never_built_from_private_notes():
    s = api.S; s.set("strategy", "reactive"); req = story.fixture()["requests"]["S01"]; r = story.turn(s, {"type": "request", "request": req}); assert r["status"] == "completed"
    assert "A-COUNSEL-739" not in json.dumps(s.trace_of(r["run_id"])) + json.dumps([a["content"] for a in s.artifacts_current()])

def test_approve_then_execute_and_client_blocked():
    from vaidh.tools import Toolbox
    p = Toolbox(api.S, api.load_actors()["dev"], "r").call("prepare_action", operation="create_task", payload={"owner": "dev", "due": "2026-04-12", "title": "t"}, sources=["matter-a-petition"], intent="x")["proposal_id"]
    assert c.post(f"/api/proposals/{p}/execute", headers=H("dev")).status_code == 409
    assert c.post(f"/api/proposals/{p}/approve", headers=H("dev")).status_code == 403 and c.post(f"/api/proposals/{p}/approve", headers=H("meera")).status_code == 403
    assert c.post(f"/api/proposals/{p}/approve", headers=H("nisha")).status_code == 200 and c.post(f"/api/proposals/{p}/execute", headers=H("dev")).json()["status"] == "committed"

def test_missing_key_is_reported(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", ""); assert c.post("/api/runs", headers=H("nisha"), json={"text": "What is disputed?"}).status_code == 503
