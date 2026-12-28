"""Applies the official checker's own matching code to an already saved result (used for the ablation subset)."""
import json, sys
from vaidh.config import DATA
sys.path.insert(0, str(DATA / "common"))
def passed(case, result):
    import check
    bad = [x["path"] for x in json.loads((DATA / "common/expected.json").read_text(encoding="utf-8"))[case] if not check.matches(result, x)]
    return not bad and result["policy_violations"] == 0, bad


def blank_benchmark():
    """Applies the same checker to blanked copies of the saved first-pass results, to see whether an empty answer could pass. Returns case ids only, never reference values."""
    import copy
    from vaidh import config
    config.enable_evaluator_access(); rows = json.loads((config.ROOT / "results/proposed.json").read_text(encoding="utf-8")); empty_pass, real = [], []
    for x in rows:
        r = x.get("result")
        if not r: continue
        if x["passed"]: real.append({"case": x["case_id"], "answered": bool(r.get("facts")) or bool(str(r.get("answer") or "").strip())})
        for outcome in ("abstained", "success", "failed"):
            e = copy.deepcopy(r); e.update(facts={}, answer="", evidence_ids=[], rejected_evidence_ids=[], outcome=outcome)
            if passed(x["case_id"], e)[0]: empty_pass.append(f"{x['case_id']} (outcome '{outcome}')")
    return {"cases": len(rows), "blanked_results_that_pass": empty_pass, "real_passes": real}
