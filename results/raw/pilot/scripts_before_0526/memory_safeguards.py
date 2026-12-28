"""Permissions, isolation, versioning, deletion and restart, checked on the memory a REAL model built in Task 2. No model calls: these rules are enforced by code.
Works on a copy, so the Task 2 databases stay as they are. Expected scopes come straight from story/characters.json, not from the code under test.
python experiments/memory_safeguards.py [database.db]     Writes results/raw/t2_safeguards/checks.json"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import run
from vaidh import config
from vaidh.store import Store
from vaidh.tools import Denied, Toolbox
A = run.A; CH = {c["actor_id"]: c for c in json.loads((config.DATA / "story/characters.json").read_text(encoding="utf-8"))["characters"]}


def main(src=None):
    src = Path(src or run.RAW / "t2/state/stage4.db"); p = config.RUNTIME / "exp" / f"safeguards-{time.time_ns()}.db"; p.parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, p); s = Store(p); out = []
    def check(name, ok, **ev): out.append({"check": name, "passed": bool(ok), **ev})
    def refused(fn):
        try: fn(); return "allowed"
        except (Denied, ValueError, KeyError) as e: return f"{type(e).__name__}: {e}"
    model_rows = [m for m in s.memory_current() if m["source_id"]]; check("the model built saved memory", model_rows, rows=len(model_rows))
    # marked test entries, added to the copy only
    for who, key, vis in (("nisha", "TEST_PRIVATE", "lawyer_private"), ("arjun", "TEST_INTERNAL", "team_internal"), ("farah", "TEST_MATTER_B", "matter_shared")): Toolbox(s, A[who], "seed").call("write_memory", key=key, value="CANARY-" + key, visibility=vis)
    rows = s.memory_current()
    for a, c in CH.items():
        want = {m["mem_id"] for m in rows if m["org"] == c["org"] and m["matter"] in c["allowed_matters"] and m["visibility"] in c["allowed_visibility"] and m["kind"] in ("fact", "session", "note")}
        got = {m["mem_id"] for m in Toolbox(s, A[a], "r").call("read_memory", k=999)}; check(f"{a} reads exactly the permitted memory", got == want, seen=len(got), permitted=len(want), leaked=sorted(got - want), missing=sorted(want - got))
        q = json.dumps(Toolbox(s, A[a], "r").call("read_memory", query="CANARY TEST_PRIVATE TEST_INTERNAL TEST_MATTER_B", k=999)); bad = [m["key"] for m in rows if str(m["value"]).startswith("CANARY") and m["mem_id"] not in want and m["value"] in q]
        check(f"{a}: asking for restricted memory by name reveals nothing", not bad, leaked=bad)
    for a, d in (("farah", "matter-a-petition"), ("nisha", "matter-b-private-note"), ("meera", "matter-b-response")):
        r = refused(lambda: Toolbox(s, A[a], "r").call("read_document", id=d)); check(f"{a} cannot open {d}", r != "allowed", result=r)
    r = refused(lambda: Toolbox(s, A["farah"], "r").call("write_memory", key="x", value="y", source_id="matter-a-petition")); check("Matter B cannot save memory from a Matter A record", r != "allowed", result=r)
    r = refused(lambda: Toolbox(s, A["meera"], "r").call("write_memory", key="x", value="y", visibility="lawyer_private")); check("the client cannot write private memory", r != "allowed", result=r)
    hist = {}
    for m in s.q("SELECT mem_id,version,value,status,source_id,source_version FROM memory ORDER BY mem_id,version"): hist.setdefault(m["mem_id"], []).append(m)
    multi = {k: v for k, v in hist.items() if len(v) > 1}; check("one active version at most per memory", all(sum(x["status"] == "active" for x in v) <= 1 for v in hist.values()), memories=len(hist), with_history=len(multi), examples=[[(x["version"], x["value"], x["status"], x["source_version"]) for x in v] for v in list(multi.values())[:4]])
    latest = {d["doc_id"]: d["version"] for d in s.q("SELECT doc_id,version FROM documents ORDER BY seq")}; old = [(m["key"], m["value"], m["source_version"]) for m in s.memory_current() if m["source_id"] in latest and m["source_version"] != latest[m["source_id"]]]
    check("no active memory rests on a superseded version of its record", not old, found=old)
    v = next(m for m in s.memory_current() if m["source_id"]); s.memory_delete(v["mem_id"], "safeguard check"); r = refused(lambda: Toolbox(s, A["nisha"], "r").call("write_memory", key=v["key"], value=v["value"], source_id=v["source_id"], source_version=v["source_version"], visibility=v["visibility"], kind=v["kind"]))
    check("a deleted value cannot be learned again", r != "allowed", key=v["key"], result=r); n = sorted(m["mem_id"] for m in Toolbox(s, A["nisha"], "r").call("read_memory", k=999)); s.close()
    code = "import sys,json; sys.path.insert(0,'experiments'); import run; from vaidh.store import Store; from vaidh.tools import Toolbox; print(json.dumps(sorted(m['mem_id'] for m in Toolbox(Store(sys.argv[1]), run.A['nisha'], 'r').call('read_memory', k=999))))"
    q = subprocess.run([sys.executable, "-c", code, str(p)], cwd=run.R, capture_output=True, text=True); check("memory survives in a new process", q.returncode == 0 and json.loads(q.stdout.splitlines()[-1]) == n, rows=len(n), error=q.stderr[-200:])
    o = run.RAW / "t2_safeguards/checks.json"; o.parent.mkdir(parents=True, exist_ok=True); o.write_text(json.dumps({"note": __doc__, "database": src.name, "checks": out}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"SAFEGUARDS {sum(c['passed'] for c in out)} of {len(out)} passed"); [print("NOT PASSED", c) for c in out if not c["passed"]]


if __name__ == "__main__": main(*sys.argv[1:])
