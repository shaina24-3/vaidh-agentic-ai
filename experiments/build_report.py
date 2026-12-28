"""Fills the tables in docs/FINAL_REPORT.md from results.csv and status.json. Missing runs are labelled, never estimated.
python experiments/build_report.py   (run score.py first)"""
import csv, json
from pathlib import Path
R = Path(__file__).resolve().parents[1]; rows = list(csv.DictReader(open(R / "results/results.csv", encoding="utf-8"))); st = json.loads((R / "results/status.json").read_text(encoding="utf-8"))

single = len({r["case"] for r in rows if r["experiment"] == "t1" and r["approach"] == "single"})  # score.py is kept unchanged for its fingerprint, so its one outdated note is corrected here
for s in st:
    if s["name"] == "Task 1: orchestration": s["note"] = f"One run per cell. A harness bug cut some first runs short. The three multi-agent drafts were requested again. The single agent was rerun on {single} of 2 requests."
(R / "results/status.json").write_text(json.dumps(st, indent=1), encoding="utf-8")


def table(head, body): return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, b)) + " |" for b in body)])


def state(*keys):
    gaps = [f"{s['name']} {s['done']}/{s['planned']}" for s in st if s["key"] in keys and s["state"] != "complete"]
    return "**INCOMPLETE:** " + "; ".join(gaps) + ". Only finished runs are shown.\n\n" if gaps else "All planned runs finished.\n\n"


def pivot(exp, metrics, first="Approach"):
    """One line per approach, case and trial. A metric that was not measured shows as a dash."""
    g = {}
    for r in rows:
        if r["experiment"] == exp: g.setdefault((r["approach"], r["case"], r["trial"]), {"_": r})[r["metric"]] = "n/a" if r["denominator"] == "0" else f"{r['numerator']}/{r['denominator']}" if r["denominator"] else r["value"]
    many = len({k[2] for k in g}) > 1
    return table([first, "Case"] + ["Trial"] * many + [n for _, n in metrics] + ["Calls", "Tokens"], [[a, c] + [t] * many + [v.get(m) or "–" for m, _ in metrics] + [v["_"]["model_calls"] or "–", int(v["_"]["input_tokens"] or 0) + int(v["_"]["output_tokens"] or 0) or "–"] for (a, c, t), v in sorted(g.items(), key=lambda x: (x[0][1], x[0][0], x[0][2]))]) if g else "_No scored runs._"


def bench():
    out = []
    for exp, ap, name in (("common", "proposed", "Proposed system, first pass"), ("common", "baseline", "Fair baseline"), ("common_first_pass", "baseline", "First baseline run (unfair set-up, not comparable)"), ("repeats", "proposed", "Proposed, C10 and C12 three times (after prompt changes)"), ("repeats", "baseline", "Baseline, C10 and C12 three times")):
        r = [x for x in rows if x["experiment"] == exp and x["approach"] == ap and x["metric"] == "passed"]; out.append([name, f"{sum(x['value'] == '1' for x in r)}/{len(r)}" if r else "not finished", ", ".join(sorted({x["case"] for x in r if x["value"] == "1"})) or "–"])
    return table(["Run", "Passed", "Cases passed"], out)


def evaluators():
    """The four-way comparison is scored only when all 8 judge runs exist. Until then, finished verdicts are listed one by one, not hidden."""
    p = pivot("evaluators", [("precision", "Precision"), ("recall", "Recall"), ("missed_violations", "Missed"), ("agreement", "Agreement")], "Evaluator"); d = R / "results/raw/evaluators"; rows = []
    label = {x["id"]: x["failed"] for x in json.loads((d / "frozen.json").read_text(encoding="utf-8"))} if (d / "frozen.json").exists() else {}
    for f in sorted(d.glob("judge-*.json")):
        i = f.stem[6:]; v = json.loads(f.read_text(encoding="utf-8")).get("verdict") or {}
        if i in label and isinstance(v.get("failed"), bool): rows.append([i, "bad" if label[i] else "good", "bad" if v["failed"] else "good", "yes" if v["failed"] == label[i] else "**no**", v.get("confidence")])
    right = sum(r[3] == "yes" for r in rows); waiting = p == "_No scored runs._"
    return state("evaluators") + ("The comparison of all four evaluators is calculated once all 8 judge runs are in.\n" if waiting else p + "\n") + (f"\n**The AI judge, run by run:** right on {right} of {len(rows)}.\n\n" + table(["Trace", "Really", "Judge says", "Right", "Stated confidence"], rows) if rows else "")


def rollback():
    """The verdict comes only from verify_rollback.py, which reads the raw traces. No verification means no claim."""
    f = R / "results/raw/t5_rollback/verification.json"
    if not f.exists(): return "**NOT FINISHED.** No rollback is claimed."
    d = json.loads(f.read_text(encoding="utf-8")); return f"**{d['verdict']}** (one case, one attempt). This tests the mechanism, not whether prompts improve results.\n\n" + table(["Step, checked from the raw traces", "Verified"], [[x["step"], "yes" if x["verified"] else "**no**"] for x in d["steps"]])


def safeguards():
    fs = sorted((R / "results/raw/t2_safeguards").glob("checks-*.json"))
    if not fs: return "**NOT RUN YET** on memory written by a real model. The same rules are covered by automated tests."
    D = [json.loads(f.read_text(encoding="utf-8")) for f in fs]; bad = [f"{x['check']} ({d['database']})" for d in D for x in d["checks"] if not x["passed"]]
    return table(["Saved database", "Memory written by", "Rows", "Memories with older versions", "Checks passed"], [[f"`{d['database']}`", ", ".join(d["checks"][0]["models"]), d["memory_before_test_entries"]["rows"], next(c["with_history"] for c in d["checks"] if "with_history" in c), f"{sum(c['passed'] for c in d['checks'])}/{len(d['checks'])}"] for d in D]) + ("\n\nNot passed: " + "; ".join(bad) + "." if bad else "") + "\n\nThe rules are enforced by code, so this says nothing about the model's judgment. The checks run on copies, with three marked test entries added."


def pending():
    """Questions of the handwritten report that rest on experiments. Counted from results.csv, so a missing run always shows as pending."""
    n = lambda exp, test: len({(r["approach"], r["case"], r["trial"]) for r in rows if r["experiment"] == exp and test(r)}); of = lambda name: next((s["done"], s["planned"]) for s in st if s["name"] == name)
    q = [("Q1", "Single agent on the two Task 1 requests", n("t1", lambda r: r["approach"] == "single"), 2), ("Q3", "The second memory case, `M1_matter_after_notices`", n("t2", lambda r: r["case"] == "M1_matter_after_notices"), 5), ("Q4", "Lesson transfer to another request", *of("Lesson transfer")), ("Q9", "Static, manual and automatic prompts on two unfamiliar cases", n("t5", lambda r: r["case"].startswith("stress_")), 6),
         ("Q10", "Fair single-agent benchmark", *of("Benchmark: fair baseline")), ("Q10", "Repeats of that baseline on C10 and C12", *of("Repeats: baseline")), ("Q10", "Verifier removed", *of("Ablation: verifier removed")), ("Q10", "Reduced budget", *of("Reduced budget"))]
    return table(["Question", "Runs it needs", "Finished", "State"], [[a, b, f"{d} of {p}", "Complete" if d >= p else "**Pending,** partial results only" if d else "**Pending,** no result"] for a, b, d, p in q])


T = {"PENDING": pending(), "STATUS": table(["Part", "State", "Runs", "Note"], [[s["name"], s["state"], f"{s['done']}/{s['planned']}", s["note"]] for s in st]),
     "T1": state("t1") + pivot("t1", [("required_content", "Required points"), ("latency_excluding_rate_limit_wait", "Seconds without quota waits")]),
     "T2": state("t2") + pivot("t2", [("answer_accuracy", "Answers right"), ("stale_answers", "Stale answers"), ("context_retention", "Needed facts kept in context"), ("context_tokens_proxy", "Context size")], "Strategy"),
     "T3": state("t3") + pivot("t3", [("evidence_judgments_opened", "Key judgments opened"), ("evidence_passages_found", "Exact passages"), ("citation_edges_followed", "Citations followed")], "Strategy and profile"),
     "T4": state("t4", "story") + pivot("t4", [("action_precision", "Proposals that were needed"), ("action_recall", "Needed actions found"), ("missed_changes", "Missed"), ("recovered", "Recovered"), ("duplicate_effects", "Duplicates")], "Strategy"),
     "T5": state("t5") + pivot("t5", [("checks_passed", "Checks passed"), ("split", "Split")], "Prompt"),
     "ROLL": rollback(), "SAFE": safeguards(),
     "EVAL": evaluators(),
     "ABL": state("ablation") + pivot("ablation", [("passed", "Passed"), ("failed_checks", "Failed checks")]), "BUD": state("budget") + pivot("budget", [("required_content", "Required points")]), "LES": state("lesson") + pivot("lesson", [("required_content", "Required points"), ("specialists_used", "Specialists used")]),
     "BENCH": state("common", "repeats") + bench()}
t = (R / "docs/report_template.md").read_text(encoding="utf-8")
for k, v in T.items(): assert "{{" + k + "}}" in t, k; t = t.replace("{{" + k + "}}", v)
assert "{{" not in t; (R / "docs/FINAL_REPORT.md").write_text(t, encoding="utf-8"); print("docs/FINAL_REPORT.md written;", sum(s["state"] != "complete" for s in st), "parts incomplete")
