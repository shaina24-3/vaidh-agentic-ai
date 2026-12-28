"""Keeps text copied from the supplied dataset out of the published run logs, and puts it back from your own copy of the dataset.

The logs record what each model was sent, so they contain passages from the dataset, which came with no licence to republish it.
In the published logs, a copied passage is replaced by a pointer when it has 200 or more characters from the court library, or 60 or more from the client records and benchmark cases. A pointer such as
    [[dataset text removed: judgments/sc-efbf193a24e75f12/7 17898-18125 e1]]
names the record, the positions in it, and how many times the text was escaped for JSON. Shorter quotations stay, because they show what a finding rests on.
Nothing is lost: restore gives back the exact files and checks each one against results/full_logs.sha256.

python experiments/dataset_text.py restore      Put the text back into results/. Needs the VAIDH_Agentic_AI_Data_230 folder
python experiments/dataset_text.py hide DEST    Write publishable copies of results/ to DEST/results. The local logs are never changed"""
import hashlib, json, re, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; D = R / "VAIDH_Agentic_AI_Data_230"; LIST = "results/full_logs.sha256"; LIBRARY, CLIENT, BLOCK, LEVELS = 200, 60, 30, 4
POINTER = re.compile(r"\[\[dataset text removed: (\S+) (\d+)-(\d+) e(\d)\]\]"); SKIP = {".db", ".db-shm", ".db-wal", ".sqlite", ".sqlite3", ".log"}


def strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, (dict, list)):
        for v in x.values() if isinstance(x, dict) else x: yield from strings(v)


def least(name): return LIBRARY if name.split("/")[0] in ("judgments", "rag-plain", "rag-metadata", "conclusions", "abstractive_summaries", "extractive_summaries", "citations", "metadata") else CLIENT


def texts():
    """Every text a run could have copied, by name. Only the files listed here are read; the two answer files are never opened."""
    out = {}
    def put(name, record):
        for k, s in enumerate(strings(record)):
            if len(s) < least(name): continue
            out[f"{name}/{k}"] = [s]; flat = re.sub(r"\s+", " ", s)
            if least(name) == CLIENT and flat != s: out[f"{name}/{k}-one-line"] = [flat]  # some prompts join the lines
    for name, f, key in (("judgments", "documents/judgments.jsonl", "document_id"), ("rag-plain", "rag/plain/documents.jsonl", "document_id"), ("rag-metadata", "rag/metadata/documents.jsonl", "document_id"),
                         *((n, f"annotations/{n}.jsonl", "document_id") for n in ("conclusions", "abstractive_summaries", "extractive_summaries", "citations", "metadata")), ("client-records", "story/documents.jsonl", None), ("requests", "story/requests.jsonl", "request_id"), ("questions", "research/questions.jsonl", "question_id")):
        for i, line in enumerate((D / f).open(encoding="utf-8")): r = json.loads(line); put(f"{name}/{r[key] if key else i}", r)
    for c in json.loads((D / "common/cases.json").read_text(encoding="utf-8")): put(f"cases/{c['id']}", c)
    for f in sorted((D / "story").rglob("*.txt")): put(f"client-files/{f.stem}", f.read_text(encoding="utf-8"))
    for v in out.values():
        for _ in range(LEVELS - 1): v.append(json.dumps(v[-1], ensure_ascii=False)[1:-1])
    return out


def index(T):
    I = {}
    for name, v in T.items():
        for e, s in enumerate(v):
            if e and s == v[e - 1]: break
            for p in range(0, len(s) - BLOCK + 1, BLOCK): I.setdefault(s[p:p + BLOCK], (name, e, p))
    return I


def hide(t, T, I):
    out, last, i, n = [], 0, 0, len(t)
    while i <= n - BLOCK:
        hit = I.get(t[i:i + BLOCK])
        if not hit: i += 1; continue
        name, e, p = hit; s = T[name][e]; a, b, q = i, i + BLOCK, p + BLOCK
        while a > last and p > 0 and t[a - 1] == s[p - 1]: a -= 1; p -= 1
        while b < n and q < len(s) and t[b] == s[q]: b += 1; q += 1
        while a < b and (t[a - 1:a] == "\\" or re.search(r"\\u[0-9a-fA-F]{0,3}$", t[max(0, a - 6):a])): a += 1; p += 1  # never cut a JSON escape in two
        while b > a and t[b - 1] == "\\": b -= 1; q -= 1
        if b - a < least(name): i += 1; continue
        out += [t[last:a], f"[[dataset text removed: {name} {p}-{q} e{e}]]"]; last = i = b
    return "".join(out) + t[last:]


def restore(t, T): return POINTER.sub(lambda m: T[m[1]][int(m[4])][int(m[2]):int(m[3])], t)
def sha(b): return hashlib.sha256(b).hexdigest()


def main_hide(dest):
    T = texts(); I = index(T); lines, chars, places = [], 0, 0
    for f in sorted((R / "results").rglob("*")):
        n = f.relative_to(R).as_posix()
        if not f.is_file() or f.suffix in SKIP or n == LIST: continue
        full = re.sub(rb"org_[a-z0-9]{20,}", b"org_HIDDEN", f.read_bytes()).decode("utf-8"); short = hide(full, T, I); o = Path(dest) / n; o.parent.mkdir(parents=True, exist_ok=True)
        if restore(short, T) != full: raise SystemExit(f"{n}: the text cannot be restored exactly")
        if f.suffix == ".json" and json.loads(full) is not None: json.loads(short)
        if short != full: lines.append(f"{sha(full.encode('utf-8'))} *{n}"); places += len(POINTER.findall(short)); chars += len(full) - len(POINTER.sub("", short))
        o.write_bytes(short.encode("utf-8"))
    text = ("\n".join(lines) + "\n").encode("ascii"); (R / LIST).write_bytes(text); (Path(dest) / LIST).write_bytes(text)
    print(f"{len(lines)} logs shortened in {places} places, {chars:,} copied characters left out; every one restores exactly")


def main_restore():
    T = texts(); done = bad = 0
    for line in (R / LIST).read_text(encoding="ascii").splitlines():
        want, n = line.split(" *", 1); f = R / n; full = restore(f.read_bytes().decode("utf-8"), T).encode("utf-8")
        if sha(re.sub(rb"org_[a-z0-9]{20,}", b"org_HIDDEN", full)) != want: bad += 1; print("NOT RESTORED, left as it was:", n); continue
        if full != f.read_bytes(): f.write_bytes(full); done += 1
    print(f"{done} logs restored, {bad} problems"); return bad


if __name__ == "__main__":
    if sys.argv[1:2] == ["hide"] and len(sys.argv) == 3: main_hide(sys.argv[2])
    elif sys.argv[1:] == ["restore"]: sys.exit(bool(main_restore()))
    else: sys.exit(__doc__)
