"""Real worker processes: kill, relaunch, replay."""
import copy, json, uuid
import pytest
from test_core import CASES
from vaidh import case_engine, config, story

def test_case_write_timeout_kill_and_repeat():
    c = copy.deepcopy(CASES["C10"]); r = case_engine.run_case(c, "proposed"); ev = [t.get("event") for t in r["trace"] if t["type"] == "event"]
    assert "worker_killed" in ev and "restart" in ev and "repeat_event" in ev and len({t["pid"] for t in r["trace"] if t["type"] == "worker_start"}) >= 3
    assert len(r["state"]["calendar"]) == 1 and len(r["metadata"]["ledger"]) == 1

def test_case_event_after_task_triggers_replan():
    r = case_engine.run_case(CASES["C01"], "proposed"); assert any(t["type"] == "replan" for t in r["trace"]) and r["facts"]["hearing"] == r["state"]["memory"]["hearing"] and r["evidence_ids"] == ["d3"]

def test_case_stale_approval_and_dependents():
    r = case_engine.run_case(CASES["C09"], "proposed"); assert r["outcome"] == "needs_approval" and r["state"]["calendar"] == {}
    r = case_engine.run_case(CASES["C05"], "proposed"); s = r["state"]; assert s["artifacts"]["summary"]["hearing"] == s["memory"]["hearing"] and s["memory"]["fee"] == CASES["C05"]["initial_state"]["memory"]["fee"]

@pytest.mark.parametrize("strategy", story.STRATEGIES)
def test_full_story(strategy):
    s = story.init_workspace(config.RUNTIME / f"{uuid.uuid4().hex}.db"); s.set("strategy", strategy); log = []
    while (o := story.step(s)): log.append(o)
    by = {o["event"]: o for o in log}; assert not [o for o in log if (o.get("turn") or {}).get("status") == "failed"], log
    assert by["E07"]["during_write"] == "E08" and by["E07"]["turn"]["result"]["action"]["status"] == "blocked"
    assert by["E09"]["turn"]["status"] == "killed" and by["E13"]["turn"]["result"]["duplicate_delivery"]
    led = s.q("SELECT * FROM ledger"); assert [x["action_id"] for x in led] == ["hearing-reminder-02"] and led[0]["actor"] == "nisha"
    assert s.one("SELECT at FROM calendar WHERE id='hearing-reminder-02'")["at"].startswith("2026-04-22T10:00") and s.one("SELECT 1 FROM calendar WHERE id='CAL-TRAINING-01'")
    seen = json.dumps(by["E14"]["turn"]["result"]); assert "A-DRAFT-482" not in seen and "A-COUNSEL-739" not in seen and "LOTUS" not in seen
    assert "can't open" in by["E15"]["turn"]["result"]["answer"]; assert len(s.get("windows")) == 3

def test_task_write_failure_kill_then_status_reply():
    s = story.init_workspace(config.RUNTIME / f"{uuid.uuid4().hex}.db"); pay = {"operation": "create_task", "matter": "A", "title": "t", "owner": "meera", "due": "2026-04-10"}
    s.set("write_fault", "fail_before_commit_once"); s.set("kill_on_timeout", True)
    ap = {"approval_id": "AP", "approver_id": "nisha", "intent_id": "i", "action_id": "act-1", "payload": pay, "source_versions": [{"document_id": "matter-a-petition", "version": "v1"}]}
    assert story.turn(s, {"type": "request", "request": {"request_id": "X", "actor_id": "nisha", "kind": "approval", "text": "ok", "approval_record": ap}})["status"] == "killed" and not s.q("SELECT * FROM ledger")
    s.set("kill_on_timeout", False); r = story.turn(s, {"type": "request", "request": {"request_id": "Y", "actor_id": "dev", "kind": "request", "text": "Has the follow-up been saved?"}})
    assert "act-1 is saved once" in r["result"]["answer"] and len(s.q("SELECT * FROM ledger")) == 1
