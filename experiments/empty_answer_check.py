"""Can an empty answer get full marks? Blanks the answer in a COPY of every finished run, then runs the real scorers on the copies. No model calls.
Scoring only: the supplied checker is applied to blanked benchmark results, and only pass or fail is printed.
python experiments/empty_answer_check.py     Writes results/rescoring/strict_v2/empty_answer_test.json"""
import copy, csv, json, os, shutil, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; T = R / f"runtime/exp/empty-{time.time_ns()}"; J = lambda f: json.loads(f.read_text(encoding="utf-8"))


def blank(exp, d):
    d = copy.deepcopy(d)
    if exp in ("t1", "budget", "lesson"): d["output"]["final"] = {}
    elif exp == "t2": d["output"] = {}
    elif exp == "t3": d["output"].update(claims=[], position="", verification=[], missing_evidence=[], qualifications=[])
    else: d["result"].update(facts={}, answer="", evidence_ids=[], rejected_evidence_ids=[])  # the outcome word is kept, which is generous to the empty answer
    return d


def main():
    n = 0
    for exp in ("t1", "budget", "t2", "t3", "t5", "lesson"):
        for f in sorted((R / "results/raw" / exp).glob("*.json")):
            if ".fail" in f.name or f.stem in ("build", "history") or f.name.startswith("proposal") or (exp == "lesson" and not f.name.startswith("unfamiliar")): continue
            o = T / exp / f.name; o.parent.mkdir(parents=True, exist_ok=True); o.write_text(json.dumps(blank(exp, J(f)), ensure_ascii=False), encoding="utf-8"); n += 1
    (T / "pilot").mkdir(parents=True, exist_ok=True); [shutil.copy(f, T / "pilot") for f in (R / "results/raw/pilot").glob("*.truncated.json")]
    p = subprocess.run([sys.executable, str(R / "experiments/score_strict.py")], env={**os.environ, "VAIDH_RAW": str(T)}, capture_output=True, text=True, encoding="utf-8")
    if p.returncode: sys.exit(p.stderr[-1500:])
    rows = list(csv.DictReader(open(T / "strict.csv", encoding="utf-8"))); full = lambda x: x.split("/")[0] == x.split("/")[1]; res = {}
    for r in rows:
        k = f"{r['experiment']} {r['metric']}"; e = res.setdefault(k, {"blanked_scores": 0, "full_marks_original_v1": [], "above_zero_original_v1": 0, "full_marks_strict_v2": [], "above_zero_strict_v2": 0}); e["blanked_scores"] += 1
        for v, col in (("original_v1", "original_v1"), ("strict_v2", "strict_v2")):
            if full(r[col]): e[f"full_marks_{v}"].append(f"{r['approach']} {r['case']} {r[col]}")
            e[f"above_zero_{v}"] += r[col].split("/")[0] != "0"
    sys.path[:0] = [str(R / "backend"), str(R / "experiments")]; from check_like import blank_benchmark
    b = blank_benchmark(); shutil.rmtree(T, ignore_errors=True)
    out = {"note": __doc__, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "runs_blanked": n, "scorers": res, "supplied_benchmark_checker": b}
    o = R / "results/rescoring/strict_v2/empty_answer_test.json"; o.parent.mkdir(parents=True, exist_ok=True); o.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(n, "runs blanked")
    for k, e in res.items(): print(f"  {k:32} full marks: original {len(e['full_marks_original_v1'])}/{e['blanked_scores']}, strict {len(e['full_marks_strict_v2'])}/{e['blanked_scores']} | above zero: original {e['above_zero_original_v1']}, strict {e['above_zero_strict_v2']}")
    print("  supplied benchmark checker:", json.dumps(b))


if __name__ == "__main__": main()
