"""Task 2 scorer, versions 2 and 3: the original rule, except that a month may be written short (v2) and the answer "false" also counts as "no" (v3). Reads the saved answers and writes ONLY to results/rescoring/task2_dates/. No model calls.

results/results.csv keeps the original (v1) scores. Report the others beside v1, never instead of it.
Why v1 is wrong: it accepts "29 March 2026" and "2026-03-29" but not "29 Mar 2026", so a correct date could count as a mistake.
v2 writes short month names in full, in every answer and every context alike, and then runs the ORIGINAL scoring function. Nothing else changes, so v2 can differ from v1 only where a date is written short.
v3 is v2, plus this: an answer that is exactly true or false is read as yes or no. The scorer wants "no" or "not", so a model that replied false was marked wrong.
v2 was written on 28 December 2026 at 07:50 by an AI assistant: after the answers to the first case had been read, and before any answer to the second case existed. v3 was written at 08:29, after three of the five second-case answers had been read, because of one of them.
python experiments/rescore_t2_dates.py"""
import csv, hashlib, re
import score
OUT = score.R / "results/rescoring/task2_dates"; MONTHS = "january february march april may june july august september october november december".split(); v1_low = score.low; v1_load = score.load


def full_months(t): return re.sub(r"\b(\d{1,2}) (jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?", lambda m: m[1] + " " + next(x for x in MONTHS if x.startswith(m[2][:3])), t)


def load_yes_no(f):
    d = v1_load(f); o = d.get("output") if isinstance(d, dict) else None
    if isinstance(o, dict) and isinstance(o.get("answers"), dict): o["answers"] = {k: {"false": "no", "true": "yes"}.get(str(v).strip().lower(), v) for k, v in o["answers"].items()}
    return d


def scored(low, load=v1_load):
    score.rows.clear(); score.low, score.load = low, load; score.t2(); score.low, score.load = v1_low, v1_load; return {(r["case"], r["approach"], r["metric"]): r for r in score.rows if r["metric"] in ("answer_accuracy", "stale_answers", "context_retention")}


def main():
    short = lambda x: full_months(v1_low(x)); a, b, c = scored(v1_low), scored(short), scored(short, load_yes_no); show = lambda r: f"{r['numerator']}/{r['denominator']}" if r["denominator"] != "" else r["value"]
    rows = [dict(evaluator="v2 and v3 post-hoc", case=k[0], strategy=k[1], metric=k[2], v1=show(a[k]), v2=show(b[k]), v3=show(c[k]), same=show(a[k]) == show(b[k]) == show(c[k]), raw_file=a[k]["trace"], raw_sha256=hashlib.sha256((score.R / a[k]["trace"]).read_bytes()).hexdigest()) for k in a if k[0].startswith("M")]
    if rows:
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / "scores.csv").open("w", newline="", encoding="utf-8") as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
    return rows


if __name__ == "__main__":
    for r in main(): print(r["case"], r["strategy"], r["metric"], r["v1"], "->", r["v2"], "->", r["v3"], "" if r["same"] else "  CHANGED")
