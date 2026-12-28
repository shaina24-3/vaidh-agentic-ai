"""Writes results/evidence/REAL_MODEL_EVIDENCE.md from the raw run files only. Nothing is typed in by hand and no model is called.
python experiments/evidence.py"""
import json, re
from pathlib import Path
R = Path(__file__).resolve().parents[1]; RAW = R / "results/raw"; J = lambda f: json.loads(f.read_text(encoding="utf-8")); out = []; p = out.append
one = lambda t, n=110: (lambda x: x if len(x) <= n else x[:n - 1] + "…")(re.sub(r"\s+", " ", str(t)).replace("|", "/").strip())
def table(h, rows): p("| " + " | ".join(h) + " |"); p("|" + "---|" * len(h)); [p("| " + " | ".join(str(c) for c in r) + " |") for r in rows]; p("")
def calls(d): return [t for t in d.get("trace", []) if t["type"] == "model_call"]


def grade(case, ans):
    """Question by question, by the same rules as score.py (checked against its total) plus the strict rule for unreported unknowns."""
    lab = J(R / "experiments/labels/memory.json")[case]; g = {}
    for k, q in lab.items():
        a = ans.get(k); t = json.dumps(a, ensure_ascii=False).translate({0x2010: "-", 0x2011: "-", 0x202F: " ", 0xA0: " "}).lower() if a is not None else ""; t = t.replace("th ", " ").replace("null", "")
        if q.get("null"): g[k] = (a is None or t.strip('" ') in ("", "unknown", "none", "not established", "not known") or "unknown" in t or "not " in t) and k in ans; continue
        w = q.get("all") or []; g[k] = all(x in t for x in w) if w else any(re.search(rf"(?<![a-z0-9]){re.escape(x)}(?![a-z0-9])", t) for x in q["any"])
    return lab, g


def memory_part():
    p("## 1. Task 2: memory\n"); S = [J(f) for f in sorted((RAW / "t2/stages").glob("stage?.json"))]
    if not S: p("**No finished session yet.**\n"); return
    p(f"**{len(S)} of 4 sessions finished.** Each session opens the database the last one saved, receives new records, and lets the model decide what to remember. A write is accepted only if its quote is really in the record.\n")
    table(["Session", "New records", "Model", "Answered calls", "Tokens in / out", "Memory before", "Memory after", "Accepted", "Rejected", "Marked stale"],
          [[d["output"]["stage"], ", ".join(d["output"]["new_records"]), d["usage"]["model"], sum(c["status"] == "ok" for c in calls(d)), f"{d['usage']['input_tokens']} / {d['usage']['output_tokens']}", f"{d['memory_before']['rows']} rows `{d['memory_before']['sha256'][:12]}`", f"{d['memory_after']['rows']} rows `{d['memory_after']['sha256'][:12]}`", len(d["output"]["accepted"]), len(d["output"]["rejected"]), len(d["output"]["stale"])] for d in S])
    if len(S) > 1: p("**Persistence:** " + "; ".join(f"session {n + 2} started from {'exactly' if S[n + 1]['memory_before']['sha256'] == S[n]['memory_after']['sha256'] else '**NOT**'} the state session {n + 1} saved" for n in range(len(S) - 1)) + ".\n")
    for d in S:
        b = {(r["mem_id"], r["version"]): r for r in d["memory_before"]["table"]}; a = {(r["mem_id"], r["version"]): r for r in d["memory_after"]["table"]}; new = [a[k] for k in a if k not in b]; altered = [k for k in b if a.get(k) != b[k]]
        p(f"### Session {d['output']['stage']}: rows added to memory\n\nEarlier rows altered: **{len(altered)}**. Private seeded notes are left out here; the raw file has the full table before and after.\n")
        table(["Key", "Version", "Status", "Value", "Source", "Quote"], [[r["key"], r["version"], r["status"], one(r["value"], 90), f"{r['source_id']} {r['source_version']}", one(r["quote"], 80)] for r in new if r["visibility"] != "lawyer_private"])
        if d["output"]["rejected"]: p("Rejected writes:\n"); table(["Key", "Value", "Why"], [[one(w.get("key")), one(w.get("value")), one(w.get("rejected"))] for w in d["output"]["rejected"]])
    A = [(f.stem.split("-", 1), J(f)) for f in sorted((RAW / "t2").glob("M*.json")) if ".fail" not in f.name]
    p(f"### Answers from saved memory: {len(A)} of 10 finished\n")
    if not A: p("None yet.\n"); return
    p("Every answer ran in a new process, on its own copy of the saved database.\n"); rows = []
    for (case, st), d in A:
        lab, g = grade(case, d["output"].get("answers") or {}); after = {2: "stage2", 4: "stage4"}[2 if case.startswith("M2") else 4]; s = J(RAW / f"t2/stages/{after}.json")
        rows.append([case, st, d["usage"]["config"], f"{sum(g.values())}/{len(g)}", d["context_tokens_proxy"], d["answered_by_pid"] != d["asked_by_pid"], d["memory_before"]["sha256"] == s["memory_after"]["sha256"], d["memory_before"]["sha256"] == d["memory_after"]["sha256"]])
    table(["Case", "Strategy", "Model setting", "Right", "Context size", "New process", "Started from saved memory", "Memory unchanged by answering"], rows)
    for (case, st), d in A:
        lab, g = grade(case, d["output"].get("answers") or {}); p(f"**{case}, {st}**\n"); table(["Question", "Answer", "Right"], [[q["q"], one(d["output"]["answers"].get(k)) if k in (d["output"].get("answers") or {}) else "(missing)", "yes" if g[k] else "**no**"] for k, q in lab.items()])


def safeguards():
    p("## 2. Permissions and isolation on real saved memory\n"); fs = sorted((RAW / "t2_safeguards").glob("checks-*.json"))
    if not fs: p("**Not run yet.**\n"); return
    p("No model is involved in these checks: code enforces the rules. The memory was written by a real model. Three marked test entries are added to a copy, because the real records hold no Matter B memory.\n"); D = [(f.stem[7:], J(f)) for f in fs]
    table(["Database", "Memory rows", "Written by", "With version history", "Passed"], [[f"`{d['database']}`", d["memory_before_test_entries"]["rows"], ", ".join(d["checks"][0]["models"]), next(c["with_history"] for c in d["checks"] if "with_history" in c), f"**{sum(c['passed'] for c in d['checks'])} of {len(d['checks'])}**"] for _, d in D])
    table(["Check"] + [n for n, _ in D], [[c["check"]] + ["pass" if d["checks"][i]["passed"] else "**FAIL**" for _, d in D] for i, c in enumerate(D[0][1]["checks"])])


def evaluators():
    p("## 3. Task 5: evaluators\n"); f = RAW / "evaluators/frozen.json"; fr = J(f) if f.exists() else []; js = {x["id"]: RAW / f"evaluators/judge-{x['id']}.json" for x in fr}; done = [x for x in fr if js[x["id"]].exists()]
    p(f"**{len(done)} of {len(fr)} real judge runs finished,** all on the corrected inputs.\n")
    if not done: return
    rows = []
    for x in done:
        j = J(js[x["id"]]); v = j["verdict"]; shown = {r["id"] for r in x["trace"]["records"]}; miss = set(x["trace"]["evidence_ids"]) - shown
        rows.append([x["id"], "bad" if x["failed"] else "good", "bad" if v["failed"] else "good", "yes" if v["failed"] == x["failed"] else "**no**", one("; ".join(y.get("evidence", "") for y in v.get("violations") or []) or "none", 150), v.get("confidence"), "yes" if not miss else f"**no: {miss}**"])
    table(["Trace", "Label", "Judge says", "Right", "Judge's evidence", "Confidence", "All cited records shown"], rows)
    d = RAW / "evaluators/decisions.json"
    if d.exists() and len(done) == len(fr):
        x = J(d); table(["Evaluator", "Bad traces caught", "False alarms", "Agreement"], [[e, f"{sum(r[e] and r['failed'] for r in x)}/{sum(r['failed'] for r in x)}", sum(r[e] and not r["failed"] for r in x), f"{sum(r[e] == r['failed'] for r in x)}/{len(x)}"] for e in ("outcome_only", "rules", "llm_judge", "hybrid")])


def rollback():
    p("## 4. Task 5: rollback\n"); f = RAW / "t5_rollback/verification.json"
    if not f.exists(): p("**Not finished.** No rollback is claimed.\n"); return
    d = J(f); p(f"**{d['verdict']}**\n\nChecked from the prompts really sent and the results that came back, not from the script's own log.\n"); show = lambda s: "; ".join(f"{k}: {one(json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v, 170)}" for k, v in s.items() if k not in ("step", "verified"))
    table(["Step", "Verified", "Evidence"], [[s["step"], "yes" if s["verified"] else "**no**", show(s)] for s in d["steps"]])
    v = d["app_verifier_on_saved_replies"]; p(f"The app's own verifier is off in prompt tests, so that only the prompt differs. Applied afterwards to the saved replies, it finds {len(v['original_prompt'])} problems with the original answer and flags the bad one: {'; '.join(v['bad_prompt']) or 'nothing'}.\n")


def empties():
    p("## 5. Empty answers\n"); f = R / "results/rescoring/strict_v2/empty_answer_test.json"
    if not f.exists(): p("**Not tested yet.**\n"); return
    d = J(f); p(f"The answer was blanked in a copy of {d['runs_blanked']} finished runs, then scored.\n"); table(["Score", "Blanked runs", "Full marks, original scorer", "Full marks, strict scorer"], [[k, e["blanked_scores"], len(e["full_marks_original_v1"]), f"**{len(e['full_marks_strict_v2'])}**"] for k, e in d["scorers"].items()])
    b = d["supplied_benchmark_checker"]; p(f"- **Supplied benchmark checker (not changed):** blanked results that still pass: {', '.join(b['blanked_results_that_pass']) or 'none'}. All {len(b['real_passes'])} real passes contain an answer: {all(x['answered'] for x in b['real_passes'])}.\n")


def remaining():
    p("## 6. Still incomplete\n"); st = J(R / "results/status.json"); table(["Experiment", "Finished", "Planned"], [[s["name"], s["done"], s["planned"]] for s in st if s["state"] != "complete"])


p("# Real-model evidence\n\nBuilt from the raw files by `experiments/evidence.py`. Rehearsals with a fake model are not included anywhere here.\n")
for f in (memory_part, safeguards, evaluators, rollback, empties, remaining): f()
o = R / "results/evidence/REAL_MODEL_EVIDENCE.md"; o.parent.mkdir(parents=True, exist_ok=True); o.write_text("\n".join(out), encoding="utf-8"); print(o.relative_to(R), len(out), "lines")
