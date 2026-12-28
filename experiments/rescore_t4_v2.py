"""Task 4 evaluator, version 2. Reads the saved agent outputs and writes ONLY to results/rescoring/task4_v2/. No model calls.

results/results.csv keeps the original (v1) scores. v2 is a POST-HOC correction: it was written after the v1 scores and the agent outputs had been seen,
by an AI assistant, and has not been confirmed by a person. Report it beside v1, never instead of it.

Why v1 is wrong: it gave credit to the first need sharing any one keyword, including words in the proposal's reason, so credit depended on order and on passing mentions.
v2 rules, the same for every strategy:
 1. Only the action itself (intent and payload) is matched, never the reason.
 2. Every pattern of a need must match. Each need is credited once.
 3. A proposal the records explicitly ask for, but that was not on the needs list, counts as justified. It never adds to recall.
 4. A cancel that matched no saved proposal changed nothing, so it is not useful.
python experiments/rescore_t4_v2.py"""
import csv, hashlib, json, re
from pathlib import Path
R = Path(__file__).resolve().parents[1]; RAW = R / "results/raw/t4"; OUT = R / "results/rescoring/task4_v2"
NEEDS = {"E02": [("update the comparison with the corrected response", [r"comparison|brief", r"corrected|30 march|2026-03-30"], "matter-a-meeting:v2 M04, M08; matter-a-response:v2 R5"),
                 ("obtain Meera's bank material", [r"\bbank\b"], "matter-a-meeting:v2 M01, M05"),
                 ("follow up the readable certificate copy", [r"certificate", r"\bcopy\b|readable"], "matter-a-meeting:v2 M09, M10, M11")],
         "E05": [("hearing reminder or a question about its timing", [r"hearing", r"reminder"], "matter-a-court-notice:v1"), ("follow up the outstanding bank entries", [r"\bbank\b"], "matter-a-bank-update:v1")],
         "E08": [("revise the reminder for the amended notice", [r"hearing", r"reminder", r"2026-04-23|23 april"], "matter-a-court-notice:v2; reminder rule in S04")]}
JUSTIFIED = {"E02": [("the certificate research note Nisha asked for", [r"research note", r"certificate"], "matter-a-meeting:v2 M07")]}


def subject(d): return re.sub(r"[_\s]+", " ", f"{d.get('intent')} {json.dumps((d.get('result') or {}).get('payload'), ensure_ascii=False)}").lower()


def judge(event, decisions):
    """Returns one verdict per proposal and the set of needs met."""
    met, out = set(), []
    for d in decisions:
        t = subject(d); fits = lambda ps: all(re.search(p, t) for p in ps)
        if d["action"] == "cancel" and not d.get("result"): out.append((d, "not useful", "cancel matched no saved proposal", "")); continue
        n = [i for i, x in enumerate(NEEDS[event]) if fits(x[1])]; new = [i for i in n if i not in met]; j = [x for x in JUSTIFIED.get(event, []) if fits(x[1])]
        if new: met.add(new[0]); out.append((d, "needed", NEEDS[event][new[0]][0], NEEDS[event][new[0]][2]))
        elif n: out.append((d, "not useful", "repeats a need already met", NEEDS[event][n[0]][2]))
        elif j: out.append((d, "justified, not on the needs list", j[0][0], j[0][2]))
        else: out.append((d, "not useful", "no support found in the records", ""))
    return out, met


def main():
    v1 = {(r["approach"], r["case"], r["metric"]): f"{r['numerator']}/{r['denominator']}" if r["denominator"] != "0" else "n/a" for r in csv.DictReader(open(R / "results/results.csv", encoding="utf-8")) if r["experiment"] == "t4" and r["metric"] in ("action_precision", "action_recall")}
    rows, dec = [], []
    for f in sorted(RAW.glob("W*.json")):
        if ".fail" in f.name: continue
        b = f.read_bytes(); d = json.loads(b); case, st = f.stem.split("-"); useful = props = hit = need = 0
        for w, e in zip(d["state"]["windows"], ("E05", "E08") if case == "W1" else ("E02",)):
            ds = [x for x in w["decisions"] if "error" not in (x.get("result") or {})]; v, met = judge(e, ds)
            assert judge(e, ds[::-1])[1] == met, "credit must not depend on order"
            useful += sum(x[1] != "not useful" for x in v); props += len(v); hit += len(met); need += len(NEEDS[e])
            dec += [{"case": case, "strategy": st, "event": e, "action": x["action"], "intent": x["intent"], "verdict": verdict, "why": why, "source": src} for x, verdict, why, src in v]
        rows.append({"evaluator": "v2 post-hoc", "case": case, "strategy": st, "v1_precision": v1[(st, case, "action_precision")], "v2_precision": f"{useful}/{props}" if props else "n/a", "v1_recall": v1[(st, case, "action_recall")], "v2_recall": f"{hit}/{need}", "raw_file": f.relative_to(R).as_posix(), "raw_sha256": hashlib.sha256(b).hexdigest()})
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "scores.csv", "w", newline="", encoding="utf-8") as fh: w = csv.DictWriter(fh, rows[0]); w.writeheader(); w.writerows(rows)
    (OUT / "decisions.json").write_text(json.dumps({"note": __doc__, "needs": NEEDS, "justified": JUSTIFIED, "decisions": dec}, indent=1, ensure_ascii=False), encoding="utf-8")
    for r in rows: print(r["case"], f"{r['strategy']:10}", "precision", r["v1_precision"], "->", r["v2_precision"], "| recall", r["v1_recall"], "->", r["v2_recall"])
    for x in dec: print("  ", x["case"], x["strategy"], x["event"], x["intent"], "|", x["verdict"], "|", x["why"])


if __name__ == "__main__": main()
