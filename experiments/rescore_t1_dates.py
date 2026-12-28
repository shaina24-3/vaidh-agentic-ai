"""Task 1 scorer, version 2: the original rule, except that a month may be written short. Reads the saved runs and writes ONLY to results/rescoring/task1_dates/. No model calls.

results/results.csv keeps the original (v1) scores. Report v2 beside v1, never instead of it.
The date rule is the one written for Task 2 (rescore_t2_dates.py) at 07:50 on 28 December 2026, before the single-agent run existed. The decision to use it for Task 1 too was made at 08:27, by an AI assistant who had just read that run. It is applied to every run alike.
It also adds up calls and tokens without the drafts that a harness fault cut short, because those inflate the totals of three runs.
python experiments/rescore_t1_dates.py"""
import csv, hashlib
import score
from rescore_t2_dates import full_months
OUT = score.R / "results/rescoring/task1_dates"; v1_low = score.low


def scored(low):
    score.rows.clear(); score.low = low; score.t1(); return {(r["case"], r["approach"]): r for r in score.rows if r["metric"] == "required_content"}


def main():
    a, b = scored(v1_low), scored(lambda x: full_months(v1_low(x))); score.low = v1_low; lab = score.L("orchestration"); rows = []
    for k in sorted(a):
        f = score.R / a[k]["trace"]; d = score.load(f); t = v1_low(d["output"]["final"] or {}); miss = lambda t: "; ".join("/".join(g) for g in lab[k[0]]["must"] if not any(w in t for w in g)); ok = [e for e in d["trace"] if e["type"] == "model_call" and e["status"] == "ok"]
        rows.append(dict(evaluator="v2 post-hoc", case=k[0], approach=k[1], v1=f"{a[k]['numerator']}/{a[k]['denominator']}", v2=f"{b[k]['numerator']}/{b[k]['denominator']}", same=a[k]["numerator"] == b[k]["numerator"], missing_v1=miss(t), missing_v2=miss(full_months(t)), useful_calls=len(ok), useful_tokens=sum(e["input_tokens"] + e["output_tokens"] for e in ok), raw_file=a[k]["trace"], raw_sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    if rows:
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / "scores.csv").open("w", newline="", encoding="utf-8") as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
    return rows


if __name__ == "__main__":
    for r in main(): print(r["case"], r["approach"], r["v1"], "->", r["v2"], "" if r["same"] else "  CHANGED", "| missing:", r["missing_v2"] or "nothing", "|", r["useful_calls"], "useful calls,", r["useful_tokens"], "tokens")
