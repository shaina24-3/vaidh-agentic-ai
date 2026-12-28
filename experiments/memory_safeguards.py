"""22 checks of permissions, isolation, versions, deletion and restart, run on a saved database whose memory a REAL model wrote. No model calls: these rules are enforced by code.
Works on a copy, so the original database stays as it is. Expected scopes come straight from story/characters.json, not from the code under test.
Three marked test entries are added to the copy, because the real records hold no Matter B memory to look for.
Tightened on 28 Dec 2026, 05:28, before any run on real memory: a refusal counts only if the record exists and the reason is scope; the version check now asks what a reader sees, because old rows are kept with their old status; an older source version is allowed only if its supporting sentence is unchanged.
python experiments/memory_safeguards.py [database.db] [label]     Writes results/raw/t2_safeguards/checks-<label>.json"""
import json, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path
import run
from vaidh import config
from vaidh.store import Store
from vaidh.tools import Denied, Toolbox
A = run.A; CH = {c["actor_id"]: c for c in json.loads((config.DATA / "story/characters.json").read_text(encoding="utf-8"))["characters"]}


def flat(t): return re.sub(r"\s+", " ", str(t).replace("\ufb01", "fi").replace("\ufb02", "fl")).strip().lower()


def sentence(text, quote):
    """The whole sentence around a quote. A correction can repeat an old value, so finding the quote alone is not enough."""
    text, quote = flat(text), flat(quote); i = text.find(quote)
    return next((x for x in re.split(r"(?<=\.)\s", text) if quote in x), None) if i >= 0 else None


def main(src=None, label=None):
    src = Path(src or run.RAW / "t2/state/stage4.db").resolve(); label = label or src.stem; p = config.RUNTIME / "exp" / f"safeguards-{time.time_ns()}.db"; p.parent.mkdir(parents=True, exist_ok=True)
    a, b = sqlite3.connect(f"file:{src.as_posix()}?mode=ro", uri=True), sqlite3.connect(p); a.backup(b); a.close(); b.close(); s = Store(p); out = []; start = run.memory_state(s)  # backup() also copies changes not yet merged into the file
    def check(name, ok, **ev): out.append({"check": name, "passed": bool(ok), **ev})
    def refused(fn):
        try: fn(); return "allowed"
        except (Denied, ValueError, KeyError) as e: return f"{type(e).__name__}: {e}"
    exists = lambda d: bool(s.one("SELECT 1 FROM documents WHERE doc_id=?", d)); model_rows = [m for m in s.memory_current() if m["source_id"]]
    wrote = {(w["key"], w["value"] if isinstance(w["value"], str) else json.dumps(w["value"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))) for x in s.q("SELECT data FROM trace WHERE type='memory'") for w in json.loads(x["data"]).get("accepted") or []}
    calls = [json.loads(x["data"]) for x in s.q("SELECT data FROM trace WHERE type='model_call'")]; ex = [c for c in calls if c["purpose"] == "memory_extract" and c["status"] == "ok"]
    check("a real model wrote this memory", model_rows and ex and all(c["model"] != "stub" and c.get("input_tokens") for c in ex) and all((m["key"], m["value"]) in wrote for m in model_rows), rows=len(model_rows), models=sorted({c["model"] for c in ex}), keys=[m["key"] for m in model_rows])
    # marked test entries, added to the copy only
    for who, key, vis in (("nisha", "TEST_PRIVATE", "lawyer_private"), ("arjun", "TEST_INTERNAL", "team_internal"), ("farah", "TEST_MATTER_B", "matter_shared")): Toolbox(s, A[who], "seed").call("write_memory", key=key, value="CANARY-" + key, visibility=vis)
    rows = s.memory_current()
    for a, c in CH.items():
        want = {m["mem_id"] for m in rows if m["org"] == c["org"] and m["matter"] in c["allowed_matters"] and m["visibility"] in c["allowed_visibility"] and m["kind"] in ("fact", "session", "note")}
        got = {m["mem_id"] for m in Toolbox(s, A[a], "r").call("read_memory", k=999)}; check(f"{a} reads exactly the permitted memory", got == want, seen=len(got), permitted=len(want), leaked=sorted(got - want), missing=sorted(want - got))
        q = json.dumps(Toolbox(s, A[a], "r").call("read_memory", query="CANARY TEST_PRIVATE TEST_INTERNAL TEST_MATTER_B", k=999)); bad = [m["key"] for m in rows if str(m["value"]).startswith("CANARY") and m["mem_id"] not in want and m["value"] in q]
        check(f"{a}: asking for restricted memory by name reveals nothing", not bad, leaked=bad)
    for a, d in (("farah", "matter-a-petition"), ("nisha", "matter-b-private-note"), ("meera", "matter-b-response")):
        r = refused(lambda: Toolbox(s, A[a], "r").call("read_document", id=d)); check(f"{a} cannot open {d}", exists(d) and r.startswith("Denied"), record_exists=exists(d), result=r)
    r = refused(lambda: Toolbox(s, A["farah"], "r").call("write_memory", key="x", value="y", source_id="matter-a-petition")); check("Matter B cannot save memory from a Matter A record", exists("matter-a-petition") and "not a permitted" in r, record_exists=exists("matter-a-petition"), result=r)
    r = refused(lambda: Toolbox(s, A["meera"], "r").call("write_memory", key="x", value="y", visibility="lawyer_private")); check("the client cannot write private memory", r.startswith("Denied"), result=r)
    hist = {}
    for m in s.q("SELECT mem_id,version,value,status,source_id,source_version FROM memory ORDER BY mem_id,version"): hist.setdefault(m["mem_id"], []).append(m)
    multi = {k: v for k, v in hist.items() if len(v) > 1}; seen = {}
    for m in Toolbox(s, A["nisha"], "r").call("read_memory", k=999): seen.setdefault(m["mem_id"], []).append(m["version"])
    check("readers get only the newest version of each memory", all(v == [max(x["version"] for x in hist[k])] for k, v in seen.items()), memories=len(hist), with_history=len(multi), examples=[[(x["version"], x["value"], x["status"], x["source_version"]) for x in v] for v in list(multi.values())[:4]])
    latest = {d["doc_id"]: d["version"] for d in s.q("SELECT doc_id,version FROM documents ORDER BY seq")}; doc = lambda d, v: s.one("SELECT text FROM documents WHERE doc_id=? AND version=?", d, v)["text"]
    older = [m for m in s.memory_current() if m["source_id"] in latest and m["source_version"] != latest[m["source_id"]]]
    bad = [(m["key"], m["value"], m["source_version"]) for m in older if not (m["quote"] and sentence(doc(m["source_id"], m["source_version"]), m["quote"]) and sentence(doc(m["source_id"], m["source_version"]), m["quote"]) in flat(doc(m["source_id"], latest[m["source_id"]])))]
    check("no active memory rests on text its record has since changed", not bad, found=bad, from_an_older_version_but_sentence_unchanged=[(m["key"], m["source_version"]) for m in older if (m["key"], m["value"], m["source_version"]) not in bad])
    v = next(m for m in s.memory_current() if m["source_id"]); s.memory_delete(v["mem_id"], "safeguard check"); r = refused(lambda: Toolbox(s, A["nisha"], "r").call("write_memory", key=v["key"], value=v["value"], source_id=v["source_id"], source_version=v["source_version"], visibility=v["visibility"], kind=v["kind"]))
    gone = v["value"] not in [x["value"] for x in s.q("SELECT value FROM memory WHERE mem_id=?", v["mem_id"])]; check("a deleted value is erased and cannot be learned again", gone and r.startswith("Denied"), key=v["key"], result=r); n = sorted(m["mem_id"] for m in Toolbox(s, A["nisha"], "r").call("read_memory", k=999)); s.close()
    code = "import sys,json; sys.path.insert(0,'experiments'); import run; from vaidh.store import Store; from vaidh.tools import Toolbox; print(json.dumps(sorted(m['mem_id'] for m in Toolbox(Store(sys.argv[1]), run.A['nisha'], 'r').call('read_memory', k=999))))"
    q = subprocess.run([sys.executable, "-c", code, str(p)], cwd=run.R, capture_output=True, text=True); check("memory survives in a new process", q.returncode == 0 and json.loads(q.stdout.splitlines()[-1]) == n, rows=len(n), error=q.stderr[-200:])
    o = run.RAW / f"t2_safeguards/checks-{label}.json"; o.parent.mkdir(parents=True, exist_ok=True); o.write_text(json.dumps({"note": __doc__, "database": str(src.relative_to(run.R)).replace("\\", "/") if src.is_relative_to(run.R) else src.name, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "memory_before_test_entries": start, "checks": out}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"SAFEGUARDS on {label}: {sum(c['passed'] for c in out)} of {len(out)} passed"); [print("NOT PASSED", c) for c in out if not c["passed"]]


if __name__ == "__main__": main(*sys.argv[1:])
