"""Runs the remaining measurements unattended: one lane per model, because Groq's daily limit is per model. Safe to stop and restart; finished work is skipped.
python experiments/run_queue.py            Progress: runtime/logs/queue.log"""
import json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; PY = sys.executable; RES = R / "results"; REP = RES / "repeats"; REP.mkdir(parents=True, exist_ok=True); LOG = R / "runtime/logs/queue.log"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "VAIDH_WAIT": "1"}; COMMON = R / "VAIDH_Agentic_AI_Data_230/common"; lock = threading.Lock()


def log(*a):
    with lock: LOG.open("a", encoding="utf-8").write(time.strftime("%H:%M:%S ") + " ".join(map(str, a)) + "\n")


def wait_quota(model, need):
    while True:
        q = json.loads((R / f"runtime/quota-{model}.json").read_text()); left = min(100, int(q["remaining_requests"]) + (time.time() - q["at"]) / 864)
        if left >= need: return
        log(model, f"has {left:.0f} requests, waiting for {need}"); time.sleep(min(900, (need - left) * 864 + 5))


def starved(f):
    """True when Groq's limit, not the agent, ended the run. Such a run measures nothing."""
    r = json.loads(f.read_text()); return any("rate limit" in str(x.get("error", "")).lower() or "rate limit" in str(((x.get("result") or {}).get("metadata") or {}).get("error")).lower() for x in r)


def case(system, cid, n, model, need, folder=REP):
    f = folder / f"{system}-{cid}-{n}.json"
    for k in range(1, 6):
        if f.exists() and not starved(f): return
        if f.exists(): f.rename(f.with_suffix(f".limited{int(time.time())}.json"))
        wait_quota(model, need)
        # 900 s instead of the default 180 s: the free tier's per-minute pacing alone can exceed 180 s.
        subprocess.run([PY, "check.py", "--only", cid, "--repeat", "1", "--timeout", "900", "--output", str(f), "--agent", PY, str(R / "adapters" / ("agent.py" if system == "proposed" else "baseline.py"))], cwd=COMMON, env={**ENV, "VAIDH_BENCH_MODEL": model}, capture_output=True)
        log("case", system, cid, n, model, "finished" if f.exists() else "NO OUTPUT")


def run(code, model, need):
    for k in range(1, 6):
        wait_quota(model, need); p = subprocess.run([PY, "-c", "import sys; sys.path.insert(0,'experiments'); " + code], cwd=R, env=ENV, capture_output=True, text=True, encoding="utf-8"); log(code, "exit", p.returncode, (p.stdout + p.stderr)[-300:].replace("\n", " | "))
        starved_run = any("FAIL" in l and ("rate limit" in l.lower() or "quota" in l.lower()) for l in p.stdout.splitlines())
        if not p.returncode and not starved_run: return  # only a run ended by quota is tried again; a poor result is kept as it is
        time.sleep(870)


def merge():
    for sys_, out in (("baseline", "base3.json"), ("proposed", "proposed3.json")):
        rows = [{**json.loads((REP / f"{sys_}-{c}-{n}.json").read_text())[0], "trial": n} for c in ("C10", "C12") for n in (1, 2, 3) if (REP / f"{sys_}-{c}-{n}.json").exists()]
        if rows: (RES / out).write_text(json.dumps(rows, indent=2)); log("merged", out, len(rows), "of 6")


def merge_baseline():
    v1 = RES / "baseline.v1.json"
    if not v1.exists(): shutil.copy(RES / "baseline.json", v1)
    new = [json.loads(f.read_text())[0] for f in sorted(REP.glob("baseline-C??-0.json"))]
    (RES / "baseline.json").write_text(json.dumps(new, indent=2)); log("merged baseline", len(new), "of 12")  # the unfair v1 runs are kept but never mixed in


# Order set on 28 Dec: the five tasks first, spread over three models because each has its own daily allowance. Benchmark repeats come last.
def big():
    for code in ("import redraft; redraft.main()", "import evaluators; evaluators.main('gpt-oss-120b')", "import run; run.t1(approaches=('single',), cases=('T1_complex', 'T1_simple'))", "import run; run.budget()"): run(code, "gpt-oss-120b", 1)
def small():
    run("import run; run.t2(model='gpt-oss-20b')", "gpt-oss-20b", 1); run("import memory_safeguards; memory_safeguards.main()", "gpt-oss-20b", 0); run("import run; run.ablation()", "gpt-oss-20b", 1); merge_baseline()
    for c, n in (("C05", 3), ("C09", 3), ("C04", 4), ("C07", 4), ("C06", 5), ("C08", 5), ("C12", 5), ("C03", 7), ("C01", 7), ("C02", 14), ("C10", 18)): case("baseline", c, 0, "gpt-oss-20b", n); merge_baseline()
def qwen():
    run("import rollback_check; rollback_check.main()", "qwen3.8-27b", 1)
    run("import run; run.t5()", "qwen3.8-27b", 1); run("import run; run.lesson()", "qwen3.8-27b", 1)
    for c, need in (("C12", 6), ("C10", 20)):
        for n in (1, 2, 3): case("baseline", c, n, "qwen3.8-27b", need); merge()


if __name__ == "__main__":
    log("queue started"); ts = [threading.Thread(target=f) for f in (big, small, qwen)]; [t.start() for t in ts]; [t.join() for t in ts]; log("queue finished")
