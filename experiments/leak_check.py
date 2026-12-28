"""Evaluation-side check: does any reference text appear in what models were sent, or in the search index? Prints counts only, never the text."""
import json, re, sqlite3, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R / "backend"))
from vaidh import config
config.enable_evaluator_access()
n = lambda t: re.sub(r"[^a-z0-9]+", " ", str(t).lower()).strip()
ref = json.loads((config.DATA / "research/reference_evidence.json").read_text(encoding="utf-8")); own = set()
for q in ref["questions"]: own |= {n(x["finding"]) for x in q["required_findings"]} | {n(c["claim"]) for c in q["checked_claims"]}
given = n(" ".join(p.read_text(encoding="utf-8") for d in ("story", "research") for p in (config.DATA / d).glob("*.json*") if p.name != "reference_evidence.json"))
own = {s for s in own if len(s) > 25 and s not in given}  # sentences that exist only in the reference file
hits = prompts = 0
def scan(o):
    global hits, prompts
    if isinstance(o, dict):
        if o.get("type") == "model_call" and o.get("prompt"): prompts += 1; t = n(json.dumps(o["prompt"], ensure_ascii=False)); hits += any(s in t for s in own)
        for v in o.values(): scan(v)
    elif isinstance(o, list): [scan(v) for v in o]
for p in list((R / "results").rglob("*.json")): scan(json.loads(p.read_text(encoding="utf-8")))
index = sum(any(s in n(l) for s in own) for prof in ("plain", "metadata") for l in (config.DATA / f"rag/{prof}/chunks.jsonl").open(encoding="utf-8"))
print(json.dumps({"reference_only_sentences": len(own), "saved_model_prompts_checked": prompts, "prompts_containing_reference_text": hits, "index_chunks_containing_reference_text": index})); sys.exit(bool(hits or index))
