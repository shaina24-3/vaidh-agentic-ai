"""Scoring only. Runs after agents finish, in its own process, and is the only project code allowed to open the reference files.
Writes results/results.csv (one metric per row). Task 3 is scored on evidence found, citations followed and quotes verified. Whether each finding is legally right needs a person; no reference text is sent to a model."""
import csv, json, os, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "backend"))
from vaidh import config, corpus
from vaidh.llm import LLM
config.enable_evaluator_access()
RAW = Path(os.environ.get("VAIDH_RAW", R / "results/raw")); L = lambda n: json.loads((R / f"experiments/labels/{n}.json").read_text(encoding="utf-8")); rows = []
load = lambda f: json.loads(f.read_text(encoding="utf-8")); low = lambda x: json.dumps(x, ensure_ascii=False).translate({0x2010: "-", 0x2011: "-", 0x202F: " ", 0x00A0: " "}).lower()


def version(exp, approach, case):
    """Which code produced the run. v1 = first pass; v2 = after the fixes listed in PROJECT_STATUS.md."""
    if exp == "common_first_pass" or (exp == "common" and approach == "proposed") or exp == "t3": return "v1"
    if exp == "t1": return "v3" if approach == "single" else "v1, final draft redone" if case == "T1_complex" and (RAW / f"pilot/T1_complex-{approach}.truncated.json").exists() else "v1, CUT SHORT" if case == "T1_complex" else "v1"
    if exp == "t4": return "v2" if (case, approach) == ("W2", "reactive") else "v1"
    return "v2"


def status():
    """Finished runs against planned runs, counted from files on disk. Nothing is estimated."""
    n = lambda d, g: sum(".fail" not in f.name for f in (RAW / d).glob(g)); ln = lambda f: len(load(R / "results" / f)) if (R / "results" / f).exists() else 0; hist = (RAW / "t5/history.json").exists(); autos = len({f.stem.rsplit("-", 1)[1] for f in (RAW / "t5").glob("dev_*-auto*.json")}) if hist else 1
    plan = [("t1", "Task 1: orchestration", n("t1", "T1_*.json") - sum(not (RAW / f"pilot/T1_complex-{a}.truncated.json").exists() for a in ("sequential", "parallel", "adaptive")), 8, "One run per cell. A harness bug cut some first runs short; those are being redone."), ("t2", "Task 2: memory and model configuration", n("t2", "*.json"), 11, "One build of the matter, 8 strategy answers, 2 answers at a second reasoning setting."),
            ("t3", "Task 3: investigation", n("t3", "R0*.json"), 9, "All runs are done. Legal correctness of the findings still needs a person."), ("t4", "Task 4: workflow and recovery", n("t4", "W*.json"), 6, "Real worker kills."), ("story", "Task 4: connected story", n("story", "*.json"), 1, "All 16 events ran. The briefs at E01 and E03 were cut short by a harness bug, since fixed, and have not been rerun."),
            ("t5", "Task 5: prompt versions", n("t5", "dev_*.json") + n("t5", "stress_*.json"), 4 + 2 * autos + 6, "Development and frozen stress cases."), ("evaluators", "Task 5: evaluators", n("evaluators", "judge-*.json"), 8, "Four evaluators on the same 8 frozen traces."),
            ("ablation", "Ablation: verifier removed", n("ablation", "C*.json"), 6, "Three cases with and without the verifier."), ("budget", "Reduced budget", n("budget", "T1_*.json"), 2, "Three model calls instead of seven."), ("lesson", "Lesson transfer", n("lesson", "*.json"), 3, "Learn once, then test without and with the lesson."), ("command", "Command Center, real run", n("command", "*.json"), 1, "Started from the page in a browser."),
            ("common", "Benchmark: proposed system", ln("proposed.json"), 12, "First pass, v1 code."), ("common", "Benchmark: fair baseline", ln("baseline.json"), 12, "Hidden from charts until all 12 are done."), ("common_first_pass", "Benchmark: first baseline run", ln("baseline.v1.json"), 12, "Kept for the record. Its setup was unfair, so do not compare it."), ("repeats", "Repeats: proposed system", ln("proposed3.json"), 6, "C10 and C12, three times each."), ("repeats", "Repeats: baseline", ln("base3.json"), 6, "C10 and C12, three times each.")]
    return [dict(key=k, name=a, done=d, planned=p, state="complete" if d >= p else "not started" if not d else "incomplete", note=t) for k, a, d, p, t in plan]


def add(exp, q, approach, changed, case, metrics, usage=None, trace="", trial=1, seconds=None):
    u = usage or {}
    for m, v in metrics.items():
        num = den = ""
        if isinstance(v, tuple): num, den = v; v = round(num / den, 3) if den else "n/a"
        rows.append(dict(experiment=exp, version=version(exp, approach, case), question=q, approach=approach, changed_component=changed, case=case, trial=trial, model=u.get("config") or u.get("model", ""), metric=m, value=v, numerator=num, denominator=den, model_calls=u.get("model_calls", ""), tool_calls=u.get("tool_calls", ""), input_tokens=u.get("input_tokens", ""), output_tokens=u.get("output_tokens", ""),
                         seconds=seconds if seconds is not None else "", rate_limit_wait=u.get("rate_limit_wait_seconds", ""), cost_usd_estimate=u.get("cost_usd_estimate", u.get("cost", "")), trace=str(trace).replace(str(R), "").replace("\\", "/").lstrip("/")))


def common():
    for sys_, f in (("baseline", "baseline.v1.json"), ("baseline", "baseline.json"), ("proposed", "proposed.json"), ("baseline", "base3.json"), ("proposed", "proposed3.json")):
        p = R / "results" / f
        if not p.exists(): continue
        if "3" not in f and len(load(p)) < 12: print(f, "has", len(load(p)), "of 12 cases; left out so a partial set is never charted against a full one"); continue
        for x in load(p): r = x.get("result") or {}; add("common_first_pass" if ".v1" in f else "common" if "3" not in f else "repeats", "Q10", sys_, "whole system", x["case_id"], {"passed": int(x["passed"]), "policy_violations": r.get("policy_violations", "n/a"), "failed_checks": ";".join(x.get("failed_checks", [])) or x.get("error", "")[:80]}, r.get("usage"), f"results/{f}", x["trial"], x["wall_seconds"])


def t1(exp="t1"):
    lab = L("orchestration")
    for f in sorted((RAW / exp).glob("T1_*.json")):
        if ".fail" in f.name: continue
        if exp == "t1" and f.stem.startswith("T1_complex") and "single" not in f.stem and not (RAW / f"pilot/{f.stem}.truncated.json").exists(): continue  # cut short by a harness bug; not scored until redone
        d = load(f); case, ap = f.stem.split("-", 1); lb = lab[case]; out = d["output"]; text = low(out["final"] or {}); caps = [t["agent"] for t in d["trace"] if t["type"] == "task_start"]; hit = sum(any(w in text for w in g) for g in lb["must"])
        m = {"required_content": (hit, len(lb["must"])), "success": int(bool(out["final"]) and hit == len(lb["must"])), "plan_errors": sum(t["type"] == "plan_error" for t in d["trace"]), "redundant_tasks": sum(t["type"] == "redundant" for t in d["trace"])}
        if ap != "single": m |= {"selection_precision": (sum(c in lb["useful"] for c in caps), len(caps)), "selection_recall": (sum(any(o in caps for o in n.split("|")) for n in lb["needed"]), len(lb["needed"]))}
        w = d["usage"]["rate_limit_wait_seconds"]; add(exp, "Q1", ap, "orchestration" if exp == "t1" else "budget 3 calls", case, {**m, "latency_excluding_rate_limit_wait": round(max(out["seconds"] - w, 0), 2)}, d["usage"], f, seconds=out["seconds"])


def t2():
    lab = L("memory")
    for f in sorted((RAW / "t2").glob("M*.json")):
        if ".fail" in f.name: continue
        d = load(f); case, st = f.stem.split("-", 1); ans = d["output"].get("answers") or {}; ctx = low(d["context"]); ok = stale = kept = need = 0
        for k, q in lab[case].items():
            a = ans.get(k); t = low(a) if a is not None else ""; t = t.replace("th ", " ").replace("null", "")
            isnull = a is None or t.strip('" ') in ("", "unknown", "none", "not established", "not known")
            if q.get("null"): ok += isnull or "unknown" in t or "not " in t; continue
            words = q.get("all") or []; good = (all(w in t for w in words) if words else any(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", t) for w in q["any"])); st_ = any(w in t for w in q.get("stale", [])) and not good; ok += bool(good); stale += st_
            if q.get("any") and "no" not in q["any"]: need += 1; kept += any(w in ctx.replace("inr ", "") for w in q["any"])
        add("t2", "Q3", st, "model configuration" if "cfg_" in st else "memory strategy", case, {"answer_accuracy": (ok, len(lab[case])), "stale_answers": stale, "context_retention": (kept, need), "context_tokens_proxy": d["context_tokens_proxy"]}, d["usage"], f, seconds=d["run"]["wall_seconds"])
    b = RAW / "t2/build.json"
    if b.exists(): s = load(b); acc = sum(len(x["accepted"]) for x in s["output"]["stages"]); rej = sum(len(x["rejected"]) for x in s["output"]["stages"]); add("t2", "Q3", "versioned_memory", "write gate", "build", {"writes_accepted": (acc, acc + rej), "facts_marked_stale": sum(len(x["stale"]) for x in s["output"]["stages"])}, s["usage"], b)


def t3():
    ref = json.loads((config.DATA / "research/reference_evidence.json").read_text(encoding="utf-8")); qs = {q["question_id"]: q for q in ref["questions"]}; ev = {e["evidence_id"]: e for e in ref["evidence"]}; W = lambda t: set(re.findall(r"[a-z0-9]{3,}", t.lower()))
    for f in sorted((RAW / "t3").glob("R0*.json")):
        if ".fail" in f.name: continue
        d = load(f); qid, st, prof = f.stem.split("-"); q = qs[qid]; o = d["output"]; need = {e for x in q["required_findings"] for e in x["evidence_ids"]}; court = [e for e in need if ev[e]["document_id"].startswith("sc-")]; got = 0; docs = 0
        for e in court:
            r = ev[e]; ps = [p for p in o["passages"].values() if p["document_id"] == r["document_id"]]; docs += bool(ps); w = W(r["text"]); got += any(len(w & W(p["text"])) >= .7 * len(w) for p in ps)
        cl = o.get("claims") or []; sup = [c for c in cl if c.get("status") == "supported"]; edges = q.get("citation_edges") or []; opened = {p["document_id"] for p in o["passages"].values()}
        add("t3", "Q5", f"{st}/{prof}", "retrieval profile" if prof == "metadata" else "investigation strategy", qid, {"evidence_passages_found": (got, len(court)), "evidence_judgments_opened": (docs, len(court)),
            "citation_edges_followed": (sum(e["from"] in opened and e["to"] in opened for e in edges), len(edges)), "published_claims_with_verified_quote": (sum(any(c["claim"] == x["text"] and c["valid"] for x in [y]) for y in sup for c in o["verification"] if c["claim"] == y["text"]), len(sup))}, d["usage"], f, seconds=o["seconds"])


def t4():
    lab = L("actions")
    def score(props, need):
        used, found = 0, set()
        for p in props:
            t = (str(p.get("intent")) + " " + str(p.get("reason")) + " " + str(p.get("payload"))).lower().replace("_", " "); h = [i for i, n in enumerate(need) if i not in found and any(w in t for w in n["words"])]
            if h: found.add(h[0]); used += 1
        return used, len(found)
    for f in sorted((RAW / "t4").glob("W*.json")):
        if ".fail" in f.name: continue
        d = load(f); case, st = f.stem.split("-"); u = p = n = fd = 0
        for w, e in zip(d["state"]["windows"], ("E05", "E08") if case == "W1" else ("E02",)):
            pr = [{**x, "payload": x.get("result")} for x in w["decisions"] if "error" not in (x.get("result") or {})]; a, b = score(pr, lab[e]); u += a; p += len(pr); fd += b; n += len(lab[e])
        led = d["state"]["ledger"]; want = ["hearing-reminder-02"] if case == "W1" else ["bank-follow-up-01"]; rs = [json.loads(r["usage"]) for r in d["state"]["runs"] if r["usage"]]; calls = [t for tr in d["trace"].values() for t in tr if t["type"] == "model_call"]
        us = {"model_calls": len(calls), "input_tokens": sum(c.get("input_tokens", 0) for c in calls), "output_tokens": sum(c.get("output_tokens", 0) for c in calls), "model": calls[0]["model"] if calls else "none needed", "rate_limit_wait_seconds": round(sum(c.get("waited_seconds", 0) for c in calls), 1), "cost_usd_estimate": round((sum(c.get("input_tokens", 0) for c in calls) * .8 + sum(c.get("output_tokens", 0) for c in calls) * 4) / 1e6, 5)}
        keep = any(t["id"] == "T-ADMIN-01" and t["status"] == "open" for t in d["state"]["tasks"]) and any(c["id"] == "CAL-TRAINING-01" for c in d["state"]["calendar"]) and any("A-COUNSEL-739" in m["value"] for m in d["state"]["memory"])
        add("t4", "Q7", st, "workflow strategy", case, {"action_precision": (u, p), "action_recall": (fd, n), "missed_changes": n - fd, "proposals_before_request": p, "recovered": int([x["action_id"] for x in led] == want), "duplicate_effects": len(led) - len({x["action_id"] for x in led}) + max(0, len(led) - 1), "unrelated_records_preserved": int(keep), "worker_killed": sum(t.get("event") == "worker_killed" for tr in d["trace"].values() for t in tr)}, us, f, seconds=d["seconds"])


def t5():
    sys.path.insert(0, str(R / "experiments")); lab = L("custom")
    from run import label_check
    for f in sorted((RAW / "t5").glob("*-*.json")):
        if ".fail" in f.name or f.name.startswith("proposal"): continue
        r = load(f)["result"]; cid, v = f.stem.rsplit("-", 1); bad = label_check(r, cid); add("t5", "Q9", v, "solver instruction", cid, {"checks_passed": (len(lab[cid]) - len(bad), len(lab[cid])), "failed_checks": ";".join(bad), "split": "final" if cid.startswith("stress") else "development"}, r["usage"], f, seconds=r["usage"]["elapsed_seconds"])
    d = RAW / "evaluators/decisions.json"
    if d.exists():
        x = load(d)
        for e in ("outcome_only", "rules", "llm_judge", "hybrid"):
            tp = sum(r[e] and r["failed"] for r in x); fl = sum(r[e] for r in x); fa = sum(r["failed"] for r in x); add("evaluators", "Q10", e, "evaluator", "8 frozen traces" if len(x) == 8 else f"{len(x)} frozen traces", {"precision": (tp, fl), "recall": (tp, fa), "missed_violations": fa - tp, "agreement": (sum(r[e] == r["failed"] for r in x), len(x))}, trace=d)


def rest():
    from check_like import passed
    for f in sorted((RAW / "ablation").glob("C*.json")):
        if ".fail" in f.name: continue
        r = load(f)["result"]; c = f.stem.split("-")[0]; ok, bad = passed(c, r); add("ablation", "Q10", f.stem.split("-")[1], "verifier removed", c, {"passed": int(ok), "failed_checks": ";".join(bad)}, r["usage"], f, seconds=r["usage"]["elapsed_seconds"])
    for f in sorted((RAW / "lesson").glob("unfamiliar-*.json")):
        if ".fail" in f.name: continue
        d = load(f); t = low(d["output"]["final"] or {}); must = [["inv-2026-017"], ["po-2026-17"], ["480,000", "480000"]]; add("lesson", "Q4", f.stem, "lesson in planner context", "unfamiliar request", {"required_content": (sum(any(w in t for w in g) for g in must), 3), "specialists_used": sum(x["type"] == "task_start" for x in d["trace"])}, d["usage"], f, seconds=d["output"]["seconds"])


if __name__ == "__main__":
    sys.path.insert(0, str(R / "experiments")); common()
    for exp in ("t1", "budget"): t1(exp)
    t2(); t3(); t4(); t5(); rest(); out = R / "results/results.csv" if "VAIDH_RAW" not in os.environ else RAW / "results.csv"
    if rows:
        with open(out, "w", newline="", encoding="utf-8") as fh: w = csv.DictWriter(fh, rows[0]); w.writeheader(); w.writerows(rows)
    st = status(); (out.parent / "status.json").write_text(json.dumps(st, indent=1), encoding="utf-8"); print(len(rows), "metric rows ->", out)
    for s in st: print(f"{s['state']:12} {s['done']:>2}/{s['planned']:<2} {s['name']}")
