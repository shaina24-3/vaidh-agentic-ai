"""Which judgment did each followed citation lead to? Reads the saved runs and writes ONLY to results/rescoring/citation_matches/. No model calls.

The app links a cited case to the library when two words of the two names agree (resolve_case in backend/vaidh/corpus.py). Common words such as "Singh" and "Punjab" count, so different cases can be linked.
Here a link is right only when BOTH parties agree, ignoring common surnames and general words. The list is short, so anyone can check it by reading the names.
Written on 28 December 2026 after the runs, when a wrong link was noticed. The app and the saved runs were not changed.
python experiments/check_citations.py"""
import csv, json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "backend"))
from vaidh import corpus
OUT = R / "results/rescoring/citation_matches"
GENERAL = set("the and of state union india ltd limited pvt private company corporation corpn others another ors anr dead through thr lrs legal representatives by major retd chairman managing director singh ram chand kumar lal".split())


def sides(name):
    """The two parties as sets of telling words. An abbreviation such as N.T.P.C. or DDA is kept whole and also compared with initials."""
    name = re.sub(r"\b((?:[A-Za-z]\.){2,})", lambda m: m[1].replace(".", "") + " ", name); parts = re.split(r"\s*\]?\s+(?:vs?|versus)\b\.?\s*", name, maxsplit=1, flags=re.I)
    if len(parts) < 2: parts = re.split(r"(?:\.|\b)v\.\s*", name, maxsplit=1, flags=re.I)
    out = []
    for p in (parts + [""])[:2]:
        words = re.findall(r"[a-z]{2,}", p.lower()); out.append({w for w in words if len(w) > 2 and w not in GENERAL} | {"".join(w[0] for w in words if w not in ("the", "of", "and"))})
    return out


def right(cited, title):
    (a, b), (x, y) = sides(cited), sides(title)
    return bool((a & x and b & y) or (a & y and b & x))


def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values(): yield from walk(v)
    elif isinstance(x, list):
        for v in x: yield from walk(v)


def main():
    links, given, asked = {}, {}, {}
    files = sorted((R / "results/raw/t1").glob("T1_*.json")) + sorted((R / "results/raw/t3").glob("*.json")) + sorted((R / "results/raw/story").glob("*.json"))
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8")); run = f"{f.parent.name}/{f.stem}"
        for n in walk(d):
            if n.get("type") == "tool_start" and n.get("tool") == "follow_citations": asked.setdefault((n.get("input") or {}).get("document_id"), set()).add(run)
            if str(n.get("via", "")).startswith("cited by") and n.get("title"): given.setdefault((re.sub(r"^cited by \S+ as ", "", n["via"]), n["title"]), set()).add(run)
    for doc, runs in asked.items():  # the same lookup the runs made; saved traces cut long tool results short
        if doc in corpus.judgments():
            for m in corpus.follow_citations(doc)["resolved"]: links.setdefault((m["cited_as"], m["title"]), set()).update(runs)
    rows = [dict(cited_case=c, opened_judgment=t, right="yes" if right(c, t) else "NO", runs=" ".join(sorted(v)), text_given_to_model_in=" ".join(sorted(given.get((c, t), ())))) for (c, t), v in links.items()]
    rows.sort(key=lambda r: (r["right"] == "yes", r["opened_judgment"], r["cited_case"])); OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "links.csv").open("w", newline="", encoding="utf-8") as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
    wrong = [r for r in rows if r["right"] == "NO"]; used = [r for r in wrong if r["text_given_to_model_in"]]
    s = {"judgments_whose_citations_were_followed": len(asked), "citations_linked": len(rows), "linked_to_the_wrong_judgment": len(wrong), "wrong_links_whose_text_reached_the_model": len(used), "runs_with_such_text": sorted({x for r in used for x in r["text_given_to_model_in"].split()}), "given_but_not_listed": [list(k) for k in given if k not in links]}
    (OUT / "summary.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8"); return rows, s


if __name__ == "__main__":
    rows, s = main(); print(json.dumps(s, indent=1, ensure_ascii=False)); [print(r["right"].ljust(3), r["cited_case"][:84], "->", r["opened_judgment"][:64], "|", len(r["runs"].split()), "run(s)", "| read" if r["text_given_to_model_in"] else "") for r in rows]
