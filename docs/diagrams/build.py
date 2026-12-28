"""Draws D1, D2 and D3 as SVG plus index.html. Run: python docs/diagrams/build.py
Every box names the file or function it stands for; `refs` are checked against the source so a renamed function fails the build."""
import re, sys
from html import escape
from pathlib import Path
HERE = Path(__file__).parent; SRC = HERE.parents[1]
INK, SUB, LINE = "#16213a", "#51607a", "#51607a"
C = {"ui": ("#eef2fa", "#5b76ad"), "run": ("#ffffff", "#24365f"), "ai": ("#f8ecef", "#8c2f45"), "gate": ("#24365f", "#16213a"), "data": ("#edf5f0", "#3f7a5c"), "ext": ("#fbf4e4", "#a57a1f"), "off": ("#f2f2f4", "#8a8f9c"), "bad": ("#fdeceb", "#b3372c")}


class D:
    def __init__(s, w, h, title, sub):
        s.w, s.h, s.t, s.o, s.refs = w, h, title, [], []
        s.o.append(f'<text x="40" y="46" font-size="25" font-weight="700" fill="{INK}">{escape(title)}</text><text x="40" y="72" font-size="14.5" fill="{SUB}">{escape(sub)}</text>')

    def box(s, x, y, w, h, title, lines=(), kind="run", ref=None, dash=False):
        f, st = C[kind]; dark = kind == "gate"; tc, lc = ("#fff", "#dbe3f3") if dark else (INK, "#33415c")
        s.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{st}" stroke-width="1.6"{" stroke-dasharray=\'6 5\'" if dash else ""}/>')
        s.o.append(f'<text x="{x+13}" y="{y+23}" font-size="15" font-weight="700" fill="{tc}">{escape(title)}</text>')
        for i, l in enumerate(lines): s.o.append(f'<text x="{x+13}" y="{y+43+i*18}" font-size="13" fill="{lc}">{escape(l)}</text>')
        if ref:
            s.o.append(f'<text x="{x+13}" y="{y+h-10}" font-size="11.5" font-family="Consolas,monospace" fill="{"#b9c7e6" if dark else SUB}">{escape(ref)}</text>'); s.refs.append(ref)

    def group(s, x, y, w, h, label, dash=False):
        s.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" stroke="#a9b4c8" stroke-width="1.3"{" stroke-dasharray=\'7 5\'" if dash else ""}/><text x="{x+14}" y="{y+21}" font-size="13" font-weight="700" fill="{SUB}">{escape(label)}</text>')

    def arrow(s, pts, label=None, at=None, dash=False, both=False, color=LINE, anchor="middle"):
        p = " ".join(f"{a},{b}" for a, b in pts); m = {"#b3372c": "r"}.get(color, "a")
        s.o.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="1.8" marker-end="url(#{m})"{f" marker-start=\'url(#{m}s)\'" if both else ""}{" stroke-dasharray=\'6 5\'" if dash else ""}/>')
        if label:
            x, y = at
            for i, l in enumerate(label.split("\n")): s.o.append(f'<text x="{x}" y="{y+i*15}" font-size="12.5" text-anchor="{anchor}" fill="{color if color!=LINE else INK}" paint-order="stroke" stroke="#fff" stroke-width="4">{escape(l)}</text>')

    def text(s, x, y, t, size=13, bold=False, color=INK): s.o.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{" font-weight=\'700\'" if bold else ""}>{escape(t)}</text>')

    def svg(s):
        mk = lambda i, c, o: f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="{o}"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
        defs = mk("a", LINE, "auto") + mk("as", LINE, "auto-start-reverse") + mk("r", "#b3372c", "auto") + mk("rs", "#b3372c", "auto-start-reverse")
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}" role="img" aria-label="{escape(s.t)}" font-family="Segoe UI,Arial,sans-serif"><defs>{defs}</defs><rect width="{s.w}" height="{s.h}" fill="#fff"/>{"".join(s.o)}</svg>'


def d1():
    d = D(1500, 1220, "D1. Implemented system", "What the code does today. Three entry paths share one tool gate, one storage design and one model client.")
    d.box(40, 95, 440, 84, "Browser UI (port 3000)", ["11 Next.js pages. Local demo: the actor is picked in a", "menu and sent as X-Actor; there is no login."], "ui")
    d.box(530, 95, 440, 84, "Experiment runner", ["Tasks 1-5, ablation, budget, lesson, connected story"], "ui", "experiments/run.py")
    d.box(1020, 95, 440, 84, "Official 12-case checker", ["Starts one adapter process per case"], "ui", "adapters/agent.py")
    d.box(40, 222, 200, 104, "FastAPI (port 8000)", ["Role checks, live trace", "stream, approvals"], "run", "vaidh/api.py")
    d.box(280, 222, 690, 104, "Story supervisor", ["Delivers fixture events, arms write faults, starts one worker process per turn.", "Kills a worker stuck on a timed-out write; the next worker recovers from SQLite."], "run", "story.py: step, turn")
    d.box(1020, 222, 440, 104, "Case supervisor", ["Same idea for benchmark cases: events, faults, real", "process kill and relaunch"], "run", "case_engine.py: run_case")
    d.arrow([(140, 179), (140, 222)]); d.arrow([(750, 179), (750, 222)]); d.arrow([(1240, 179), (1240, 222)])
    d.arrow([(240, 262), (280, 262)])
    # story worker
    d.group(280, 362, 690, 196, "Story worker process: one turn, no state of its own", True)
    d.box(296, 394, 318, 148, "Between requests", ["reactive: wait for a request", "proactive: review every record", "adaptive: rule gate, then one review", "Review = 1 model call + fixed rules"], "ai", "story.py: window_turn, review_changes")
    d.box(630, 394, 324, 148, "On a request", ["approval: execute or reconcile, no model", "'was it saved?': read receipts, no model", "brief: ingest memory, then orchestrate", "other: one grounded reply"], "ai", "story.py: request_turn, execute")
    d.arrow([(625, 326), (625, 362)])
    # case worker
    d.group(1020, 362, 440, 344, "Case worker process: does not use the orchestrator", True)
    d.box(1036, 394, 408, 196, "Proposed system", ["1 gather records, memory, state in parallel", "2 plan (model), then 3 solve (model)", "4 fixed-rule verifier: quote, date, authority", "5 one repair, then abstain on what is unproved", "6 write memory, repair dependents, act", "Re-solves if a record arrives mid-plan"], "ai", "case_engine.py: proposed, verify, act")
    d.box(1036, 604, 408, 88, "Baseline", ["One tool-calling agent. Same model, tools, limits", "and tool gate"], "ai", "case_engine.py: baseline")
    d.arrow([(1240, 326), (1240, 362)])
    # orchestrator
    d.group(40, 596, 930, 262, "Orchestrator: single, sequential, parallel or adaptive over the same specialists (orchestrator.py)")
    d.box(56, 630, 214, 96, "make_plan (LangGraph)", ["Planner picks specialists", "and dependencies"], "ai", "orchestrator.py: adaptive")
    d.box(56, 750, 214, 92, "execute (LangGraph)", ["Defers work over budget,", "runs dependency waves"], "run", "orchestrator.py: _waves")
    d.arrow([(140, 726), (140, 750)]); d.arrow([(225, 726), (225, 738), (285, 738), (285, 680), (270, 680)], "plan error:\none retry", (290, 700), color="#b3372c", anchor="start")
    d.arrow([(270, 800), (372, 800)])
    d.box(372, 630, 584, 212, "Specialists (six)", ["read_records: client records, no model", "doc_intel: compare the parties' records, 1 model call", "memory: recall facts and lessons, no model", "case_profile: saved NLP outputs for judgments, no model", "research: search, follow citations, challenge with new evidence, then", "check every quote against its passage, up to 2 successful model calls", "draft: final work product from its dependencies, 1 model call"], "ai", "orchestrator.py: SPECIALISTS + investigate.py: investigate, check_quotes")
    d.arrow([(792, 558), (792, 596)], "brief or research request", (800, 582), anchor="start")
    d.arrow([(90, 326), (90, 596)], "Command page:\nruns inside the\nAPI process", (98, 440), anchor="start")
    d.arrow([(530, 137), (505, 137), (505, 200), (262, 200), (262, 575), (262, 596)], "Task 1 (Task 3 calls research alone)", (270, 580), anchor="start")
    # gate
    d.box(40, 906, 1420, 84, "Toolbox: the only way agents call tools", ["matter AND visibility check  |  call budget  |  exact approved payload  |  source version still current  |  action ID used once  |  effect + receipt in one transaction  |  fault injection"], "gate", "tools.py: Toolbox")
    d.arrow([(500, 858), (500, 906)]); d.arrow([(1240, 706), (1240, 906)]); d.arrow([(995, 540), (995, 906)]); d.o.append(f'<line x1="970" y1="540" x2="995" y2="540" stroke="{LINE}" stroke-width="1.8"/>')
    # data
    d.box(40, 1036, 500, 104, "SQLite, one file per workspace or run", ["documents, memory versions, proposals, approvals, tasks,", "calendar, outbox, receipts (ledger), audit, trace"], "data", "store.py: Store")
    d.box(570, 1036, 440, 104, "Supplied public library (read only)", ["230 judgments, 8 NLP units, 2 vector profiles;", "bge-m3 encodes new queries on port 8099"], "data", "corpus.py: search, follow_citations")
    d.box(1040, 1036, 420, 104, "Groq API", ["Every model call: call budget, pacing, JSON repair.", "Three models; none has storage access"], "ext", "llm.py: LLM")
    d.arrow([(290, 990), (290, 1036)], both=True); d.arrow([(790, 990), (790, 1036)], both=True)
    d.text(1052, 1024, "agents call models directly, not through the Toolbox", 12.5, color=SUB)
    d.text(40, 1170, "Outside the Toolbox but still checked in code: approvals and memory deletion (api.py), workflow reads of proposals and drafts (story.py), marking facts stale (memory.py), public library pages.", 13, color=INK)
    d.text(40, 1194, "Evaluation runs offline, never as a live agent: check.py and score.py open the answer files in their own processes; every agent process blocks those two files (config.py).", 13, color=INK)
    return d


def d2():
    d = D(1500, 760, "D2. Alternative design: event blackboard", "NOT IMPLEMENTED. A design we compared against on paper; no measured results exist for it.")
    d.o.append('<rect x="1190" y="24" width="270" height="36" rx="18" fill="#fdeceb" stroke="#b3372c"/><text x="1325" y="47" text-anchor="middle" font-size="14" font-weight="700" fill="#b3372c">Not implemented</text>')
    k = dict(dash=True)
    d.box(40, 110, 250, 80, "Requests and new records", ["Appended as events"], "ui", **k)
    d.box(400, 110, 1060, 80, "Shared append-only event log", ["Agents never call each other. Each one reads new events, claims work it can do, and appends its result with the event it answers."], "data", **k)
    d.arrow([(290, 150), (400, 150)])
    for i, (t, l) in enumerate([("Document agent", ["Claims: new record", "Posts: conflicts, facts"]), ("Memory agent", ["Claims: facts", "Posts: versions, stale marks"]), ("Research agent", ["Claims: open legal question", "Posts: claims with quotes"]), ("Drafting agent", ["Claims: verified claims", "Posts: draft"]), ("Workflow agent", ["Claims: material change", "Posts: proposal"])]):
        x = 400 + i * 215; d.box(x, 270, 200, 96, t, l, "ai", **k); d.arrow([(x + 100, 190), (x + 100, 270)], both=True)
    d.box(40, 270, 250, 96, "Quiet-period monitor", ["Declares a request finished", "when no new event arrives"], "run", **k); d.arrow([(400, 175), (345, 175), (345, 318), (290, 318)])
    d.box(1045, 426, 415, 72, "Same Toolbox gate and human approval", ["This part would not change"], "gate"); d.arrow([(1360, 366), (1360, 426)])
    d.text(40, 548, "Why D1 was built instead", 17, True)
    rows = [("", "D1: central planner (built)", "D2: event blackboard (paper only)"), ("When to stop", "The plan ends, or the call budget does", "Needs a quiet-period rule, which can stop too early or late"), ("Cost of one request", "Bounded by one call budget", "Agents can trigger each other, so harder to bound"), ("Adding an agent", "Add it to the specialist list the planner sees", "Subscribe it to the log; nothing else changes"), ("Explaining a result", "One plan and one trace", "Must be rebuilt from many events")]
    for i, r in enumerate(rows):
        y = 580 + i * 34
        for x, t in zip((40, 280, 800), r): d.text(x, y, t, 14, i == 0 or x == 40)
        d.o.append(f'<line x1="40" y1="{y+11}" x2="1460" y2="{y+11}" stroke="#d5dae4"/>')
    return d


def d3():
    d = D(1500, 960, "D3. Memory lifecycle", "Implemented, in backend/vaidh/memory.py, tools.py and store.py. Facts are versioned rows, never edited in place, except that deletion erases content.")
    d.box(40, 110, 250, 110, "Record arrives", ["Stored with its version,", "matter, visibility and hash"], "ui", "store.py: add_document")
    d.box(350, 110, 270, 110, "Model proposes facts", ["Each with a source, version", "and exact quote"], "ai", "memory.py: ingest")
    d.box(680, 100, 360, 130, "Check 1: is it supported?", ["Source is one of the new records", "Quote is in that exact version", "A weaker source may not overwrite", "a stronger one"], "gate", "memory.py: ingest")
    d.box(1100, 100, 360, 130, "Check 2: may it be saved?", ["Actor may read and write at that visibility", "Fact inherits the stricter source visibility", "Value was not deleted before"], "gate", "tools.py: t_write_memory")
    d.arrow([(290, 165), (350, 165)]); d.arrow([(620, 165), (680, 165)]); d.arrow([(1040, 165), (1100, 165)], "yes", (1070, 155))
    d.box(880, 290, 300, 76, "Rejected", ["Reason is kept in the trace"], "bad"); d.arrow([(860, 230), (860, 328), (880, 328)], "no", (846, 275), color="#b3372c", anchor="end"); d.arrow([(1140, 230), (1140, 290)], "no", (1128, 264), color="#b3372c", anchor="end")
    d.box(1100, 440, 360, 128, "Active fact, version N", ["Value, source and version, quote, visibility", "A correction adds version N+1;", "older versions stay as history"], "data", "store.py: memory_put")
    d.arrow([(1330, 230), (1330, 440)], "yes: saved", (1340, 340), anchor="start")
    d.box(680, 440, 330, 128, "Stale", ["A newer source version no longer contains", "the supporting sentence. Kept as history,", "not retrieved"], "off", "memory.py: stale_after_versions")
    d.arrow([(1100, 484), (1010, 484)], "source\nreplaced", (1055, 456)); d.arrow([(1010, 534), (1100, 534)], "learned\nagain", (1055, 552))
    d.box(1100, 640, 360, 128, "Deleted", ["Value and quote erased from every version.", "A hash stays, so the same value cannot be", "learned again"], "bad", "store.py: memory_delete")
    d.arrow([(1280, 568), (1280, 640)], "team member deletes", (1290, 608), anchor="start")
    d.box(350, 440, 270, 128, "Retrieved for a question", ["Active only, and matter AND", "visibility must both allow it;", "word-ranked if over the limit"], "gate", "tools.py: t_read_memory")
    d.arrow([(1100, 556), (1080, 556), (1080, 596), (485, 596), (485, 568)], "active facts only", (800, 612))
    d.box(40, 440, 250, 128, "Model context", ["Only what this actor may see"], "ai"); d.arrow([(350, 504), (290, 504)])
    d.box(40, 640, 580, 128, "Execution lessons", ["One planning rule plus when it applies, learned from an earlier run's trace,", "stored as kind 'lesson' and given to the planner. No names, dates or answers", "are requested. Created only by the lesson experiment, not automatically."], "off", "memory.py: learn")
    d.arrow([(330, 640), (330, 620), (440, 620), (440, 568)])
    d.box(680, 640, 330, 128, "Process killed", ["Memory lives only in SQLite, so a new", "worker reads the same facts"], "run", "story.py: turn")
    d.text(40, 820, "Two other places keep content after a deletion:", 14, True)
    d.text(40, 844, "the original record itself, and earlier run traces or drafts that quoted the fact. Deletion covers memory only.", 14)
    d.text(40, 884, "Compared in Task 2 (memory.py: context):", 14, True)
    d.text(40, 908, "recent history (last 2 records), full history, rolling summary, and the versioned memory shown here.", 14)
    return d


def check(refs):
    bad = []
    for r in refs:
        for part in r.split(" + "):
            f, _, names = part.partition(": "); p = next((q for q in (SRC / "backend/vaidh" / f.replace("vaidh/", ""), SRC / f) if q.exists()), None)
            if not p: bad.append(f); continue
            t = p.read_text(encoding="utf-8"); bad += [f"{f}:{n}" for n in names.split(", ") if n and not re.search(rf"(def|class) {n}\b|^{n} = ", t, re.M)]
    return bad


if __name__ == "__main__":
    pages = []
    for n, f in (("D1-implemented-system", d1), ("D2-alternative-design", d2), ("D3-memory-lifecycle", d3)):
        d = f(); bad = check(d.refs)
        if bad: sys.exit(f"{n}: these references no longer exist in the code: {bad}")
        (HERE / f"{n}.svg").write_text(d.svg(), encoding="utf-8"); pages.append(d.svg()); print(n, len(d.refs), "code references verified")
    (HERE / "index.html").write_text('<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>VAIDH diagrams</title><style>body{margin:0;padding:24px;background:#e9ecf2}svg{display:block;width:100%;height:auto;max-width:1500px;margin:0 auto 24px;border-radius:10px}@media print{body{padding:0;background:#fff}svg{page-break-after:always}@page{size:A4 landscape;margin:8mm}}</style>' + "".join(p.replace('id="a', f'id="d{i}a').replace('id="r', f'id="d{i}r').replace("url(#", f"url(#d{i}") for i, p in enumerate(pages)) + "</html>", encoding="utf-8")
