"""Strict scores, version 2, kept apart from the originals in results/results.csv. No model calls and no change to any run.
Two rules, the same for every approach:
 1. No answer, no marks: a run that returned no answer gets 0 on every answer or evidence score.
 2. "Unknown" must be said: where the right answer is "unknown", a missing field does not count.
Otherwise the original scoring code is used as it is. Rules were written on 28 Dec 2026, 05:31, before any Task 2 answer existed but after some Task 5 and all Task 1 and 3 runs.
python experiments/score_strict.py     Writes results/rescoring/strict_v2/scores.csv (or $VAIDH_RAW/strict.csv)"""
import csv, os, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "experiments"))
import score
from run import label_check_strict
KEEP = {"t1": ("required_content",), "budget": ("required_content",), "t2": ("answer_accuracy",), "t3": ("evidence_judgments_opened", "evidence_passages_found", "citation_edges_followed"), "t5": ("checks_passed",), "lesson": ("required_content",)}


def answered(exp, d):
    o = d.get("output") or {}
    if exp in ("t1", "budget", "lesson"): return bool(o.get("final"))
    if exp == "t2": return bool(o.get("answers"))
    if exp == "t3": return bool(o.get("claims"))
    r = d.get("result") or {}; return bool(r.get("facts")) and bool(str(r.get("answer") or "").strip())


def main():
    for e in ("t1", "budget"): score.t1(e)
    score.t2(); score.t3(); score.t5(); sys.path.insert(0, str(R / "experiments")); score.rest(); lab = score.L("memory"); cus = score.L("custom"); out = []
    for r in score.rows:
        if r["metric"] not in KEEP.get(r["experiment"], ()) or r["denominator"] in ("", 0): continue
        f = Path(r["trace"]); f = f if f.is_absolute() else R / f
        if not f.exists(): f = score.RAW / r["experiment"] / f.name
        d = score.load(f); n, N = r["numerator"], r["denominator"]; ok = answered(r["experiment"], d)
        if not ok: s, why = 0, "no answer returned"
        elif r["experiment"] == "t2":
            miss = [k for k, q in lab[r["case"]].items() if q.get("null") and k not in d["output"]["answers"]]; s, why = n - len(miss), "unknown not reported: question " + ", ".join(miss) if miss else ""
        elif r["experiment"] == "t5": bad = label_check_strict(d["result"], r["case"]); s, why = len(cus[r["case"]]) - len(bad), "; ".join(bad)
        else: s, why = n, ""
        out.append({"experiment": r["experiment"], "approach": r["approach"], "case": r["case"], "metric": r["metric"], "original_v1": f"{n}/{N}", "strict_v2": f"{s}/{N}", "same": n == s, "answered": ok, "reason": why, "trace": r["trace"]})
    o = Path(os.environ["VAIDH_RAW"]) / "strict.csv" if "VAIDH_RAW" in os.environ else R / "results/rescoring/strict_v2/scores.csv"; o.parent.mkdir(parents=True, exist_ok=True)
    with open(o, "w", newline="", encoding="utf-8") as fh: w = csv.DictWriter(fh, out[0]); w.writeheader(); w.writerows(out)
    print(len(out), "scores;", sum(x["same"] for x in out), "the same as the original;", sum(not x["answered"] for x in out), "runs without an answer")
    for x in out:
        if not x["same"]: print("  differs:", x["experiment"], x["approach"], x["case"], x["original_v1"], "->", x["strict_v2"], x["reason"])


if __name__ == "__main__": main()
