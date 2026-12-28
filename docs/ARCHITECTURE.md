# Architecture

The diagrams are drawn from the code by `docs/diagrams/build.py`, which fails if a function named in a box no longer exists.

| Diagram | Status |
|---|---|
| [D1 Implemented system](diagrams/D1-implemented-system.svg) | Implemented |
| [D2 Alternative design](diagrams/D2-alternative-design.svg) | **Not implemented**: a paper comparison, no measured results |
| [D3 Memory lifecycle](diagrams/D3-memory-lifecycle.svg) | Implemented |

![D1](diagrams/D1-implemented-system.svg)
![D2](diagrams/D2-alternative-design.svg)
![D3](diagrams/D3-memory-lifecycle.svg)

## Easy to get wrong when explaining D1
- **Two engines.** The 12 benchmark cases run in `case_engine.py`, not in the LangGraph orchestrator. They share the Toolbox, storage and model client.
- **LangGraph has two nodes,** `make_plan` and `execute`. The specialists are functions run in dependency waves, not graph nodes.
- **Evidence verification is a step, not a separate agent.** It is fixed code inside research (`check_quotes`) and inside the case engine (`verify`).
- **Workflow runs outside the orchestrator,** in the story worker: change review, approval, execution, recovery.
- **Evaluation is offline.** No evaluation agent takes part in a live run.
- **Command-page runs happen inside the API process.** Only story turns and benchmark cases use killable worker processes.
- **There is no login.** The UI picks an actor and sends it as a header. Access rules are enforced for that actor, but the actor is not authenticated.

## Answer files
`common/expected.json` and `research/reference_evidence.json` are blocked in every process that loads `vaidh.config`. Only the supplied `check.py`, `experiments/score.py` and `experiments/check_like.py` may read the first, and only `score.py` and `experiments/leak_check.py` the second. No reference text is sent to a model.
