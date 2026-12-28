# VAIDH: agentic matter intelligence

A working prototype that helps a small legal team run a matter. It plans research, remembers facts with their sources, investigates court judgments and carries out approved follow-ups.

Individual project for the IIT Kanpur Exploration Lab Agentic AI assignment.

> **This is a prototype, not legal advice.** The client matters are fictional. No lawyer has reviewed the legal findings, and some are known to be wrong. Several experiments are unfinished: see [Results so far](#results-so-far).

## Features
| Task | What it does |
|---|---|
| 1. Orchestration | Plans a request, then runs research, memory and drafting in sequence, in parallel or adaptively. A single-agent version exists for comparison |
| 2. Memory | Saves facts with their source, version and quote. A correction marks the old fact as out of date without erasing its history |
| 3. Investigation | Searches 230 court judgments in one pass, in rounds, or with a step that looks for contrary authority. Every quote is checked against its source |
| 4. Workflow | Suggests follow-ups, waits for exact approval, and recovers when a worker is killed without repeating an action |
| 5. Evaluation | Compares prompt versions, evaluators and the supplied 12-case benchmark |

One set of access rules covers all five: six people, two matters that must stay apart, and client, internal and private material.

## Architecture
![The implemented system](docs/diagrams/D1-implemented-system.png)

**The model plans, selects, reads and proposes. Code decides what may be read, what counts as evidence and what may be executed.**

| Part | Where |
|---|---|
| Orchestrator (LangGraph) | `backend/vaidh/orchestrator.py` |
| Benchmark case engine | `backend/vaidh/case_engine.py`, `adapters/` |
| Permissions and tools | `backend/vaidh/policy.py`, `tools.py` |
| Memory and storage (SQLite) | `backend/vaidh/memory.py`, `store.py` |
| Investigation and search | `backend/vaidh/investigate.py`, `corpus.py`, `encoder_service.py` |
| Workflow, approval and recovery | `backend/vaidh/story.py` |
| API and web pages | `backend/vaidh/api.py`, `frontend/src/app` |
| Experiments and raw evidence | `experiments/`, `results/` |

- **Access** needs the right matter and the right visibility. It is checked at search, memory, run history and execution.
- **Actions** need an approval that matches the exact content and still-current sources. The effect and its receipt are saved together, under one action ID.
- **Restarts are real.** The supervisor kills the worker process, and a new one recovers from SQLite.
- **Answer files** are blocked in every agent process. Only `score.py`, `check_like.py` and `leak_check.py` in `experiments/` lift the block, and the official checker runs separately. No answer text is sent to a model.

More detail, a design that was considered but not built (D2) and the memory lifecycle (D3) are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Technologies
- **Backend:** Python 3.12, FastAPI, LangGraph, Pydantic, SQLite, NumPy
- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS, Radix, Recharts, Framer Motion
- **Models:** gpt-oss-120b, gpt-oss-20b and Qwen 3.8 27B through Groq's free tier; `BAAI/bge-m3` for search, run locally
- **Tests:** pytest, with a scripted test model that needs no key

## Set up
You need Windows, Python 3.12, Node 20 or later, about 5 GB of free disk and 8 GB of RAM. No GPU is needed.

**1. Add the dataset.** The supplied dataset is not in the GitHub repository, because it came with no licence to republish it. **The app and tests do not run without it.** Copy your own `VAIDH_Agentic_AI_Data_230` folder into the project folder. Skip this step if you are using the submission ZIP, which includes it.

**2. Install.**
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
```

**3. Add a free Groq key.** Copy the example file, then paste your key into `.env`. Git ignores that file.
```powershell
Copy-Item .env.example .env
```

| Variable | Meaning |
|---|---|
| `GROQ_API_KEY` | Required for every model call. Without it the app reports an error instead of showing a sample answer |
| `VAIDH_MODEL` | Default model (`gpt-oss-120b`) |
| `VAIDH_BENCH_MODEL` | Model used by the command-line adapters (`gpt-oss-20b`) |

**4. Download the search model** (2.27 GB). The first semantic search needs it, at the revision in `rag/encoder.json`.
```powershell
.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download as s; s('BAAI/bge-m3', revision='5617a9f61b028005a4858fdac845db406aefb181')"
```

## Run and reset
- `.\run.ps1` starts the encoder (8099), the API (8000) and the web app at http://localhost:3000. All three listen on `127.0.0.1`, so other devices on the network cannot open them.
- `.\reset.ps1` clears only the demo workspace. Stop the API first.

Every benchmark case and experiment creates its own database under `runtime/`, so reset and resume never mix.

## Tests and experiments
| What | Command (Git Bash) |
|---|---|
| All 40 tests, with a scripted test model | `sh test.sh` |
| Common benchmark | `sh experiments/benchmark.sh baseline`, `... proposed`, `... repeats` |
| Tasks 1 to 5 | `.venv/Scripts/python.exe experiments/run.py t1` (also `t2 t3 t4 t5 lesson ablation budget story`) |
| Evaluator comparison | `.venv/Scripts/python.exe experiments/evaluators.py` |
| Everything still missing, within daily limits | `.venv/Scripts/python.exe experiments/run_queue.py` |
| Put the dataset text back into the run logs (GitHub copy only) | `.venv/Scripts/python.exe experiments/dataset_text.py restore` |
| Score everything into `results/results.csv` | `.venv/Scripts/python.exe experiments/score.py` |
| Rebuild the tables in `docs/FINAL_REPORT.md` | `.venv/Scripts/python.exe experiments/build_report.py` |
| Check that no answer text reached a model | `.venv/Scripts/python.exe experiments/leak_check.py` |
| Build and check the submission ZIP | `.\package.ps1` (PowerShell) |

- Finished runs are reused. A failed attempt is kept as `*.failN.json`. Start the encoder before `t1` or `t3`.
- The app and tests do not need the two answer files, `common/expected.json` and `research/reference_evidence.json`. They are in neither the repository nor the ZIP. The official checker and `score.py` do need them, from your own copy of the dataset.

## Results so far
**Not all five tasks are fully validated.** All five are built, but only Tasks 3 and 4 have every planned run, and no person has confirmed the legal findings. The comparisons in Tasks 1 and 2 are finished, but the lesson test on an unfamiliar request, which both need, is not. Experiments stopped at 09:35 IST on 28 December 2026. Counts are in [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md), section 1. Most results are single runs, so differences may be chance.

| Question | Measured | What it does not show |
|---|---|---|
| Does it solve the supplied benchmark? | 5 of 12 cases passed on the first pass | **Not that it beats a single agent.** The fair comparison is unfinished |
| Do several agents beat one? | **Not shown.** One agent working alone covered as many required points as the three multi-agent designs, with less than half the tokens: 2 of 2 on the simple request and 5 of 6 on the complex brief (first scored 3 of 6, because the scorer rejected its date format). But on the complex brief it never searched the judgments, and it cited a case that does not exist | One run per request |
| Does it find the legal evidence? | All 9 planned investigation runs finished. Coverage varied by strategy. **Following a citation often opened the wrong judgment:** 16 of 21 links | **Not legal correctness.** Checking the sources found six errors, [listed here](docs/TASK3_REVIEW.md). An AI made that review and no person has confirmed it |
| Does work survive a crash? | All 6 interrupted runs recovered, with no duplicate action | No workflow strategy was shown to be better overall |
| Are access rules enforced? | 22 of 22 checks passed on each of two memory databases written by real models | Code enforces the rules, so this says nothing about the model's judgment |
| Does saved memory beat simply resending the history? | **No.** Over two cases and 14 questions, versioned memory got 6 right, recent history 7, a rolling summary 7 and full history 10. With two scorer faults corrected, the summary gets 10 and full history 11, and the others do not change. The summary needed about a fifth of full history's context | One run each. No strategy gave an out-of-date answer, so this does not show that saving versions prevents one |
| Can an AI judge spot a faulty run? | **Not reliably.** It caught 2 of 4 faulty runs and wrongly failed 1 of 4 correct ones, always with at least 99% stated confidence. Fixed rules caught 1 of 4 with no false alarm | Eight runs from four cases, with planted faults. No evaluator caught the two wrong dates |
| Does a rewritten prompt do better? | **Not shown.** All three prompts passed the first unfamiliar case, 4 of 4 checks. On the second, the automatic prompt passed 4 of 4 and the original and manual prompts 3 of 4. That extra point came from the name the model gave to one field, not from the instruction that was added | One run per prompt and case. The automatic prompt had already been rejected, because it fixed nothing on the development cases |
| Can a harmful prompt be undone? | Yes, in one real test: a bad prompt made an answer wrong, the old prompt was restored, and the same test passed again | One case, with a prompt written to fail it. It tests the mechanism, not whether prompts improve results |

**Unfinished:** the fair single-agent benchmark (1 of 12), its repeats (0 of 6), the test without the verifier (0 of 6), the reduced budget (1 of 2) and lesson transfer (1 of 3). The counts are finished runs out of planned runs. Experiments stopped at 09:35 IST, to leave time for the final checks. The free tier's daily limit had not allowed more by then. No result is claimed for a run that did not finish.

**Pending report questions: Q4 and Q10.** Q4: lesson transfer finished 1 of 3 runs, so a lesson was written but never tested. Q10, in part: the fair benchmark, its repeats, the test without the verifier and the reduced budget did not finish. Nothing is concluded from the missing runs.

Known scoring faults and their separate, exploratory corrections are in [docs/AUDIT.md](docs/AUDIT.md). Original scores were never overwritten.

## Limitations
- The quote check proves that a quote exists, not that it supports the claim.
- Case names are matched loosely, so following a citation can open the wrong judgment. [Every link is listed here](results/rescoring/citation_matches/links.csv).
- A worker that is killed loses its count of model calls. Benchmark case C10 fails for that reason, although its reminder was saved exactly once each time.
- Approvals, "has it been saved?" questions and reminder times use fixed rules. They recognise only the wordings they were written for. For example, after blocking an outdated approval, the code asks for a new one only if the model uses one of two field names.
- Hearing dates in notices are read by pattern. An unusual format would leave the date unknown.
- The free tier allows 100 requests a day per model, so samples are small.
- There is no login. The user chooses who they are acting as, as the assignment allows.
- Deleting a memory does not delete the source record or old run logs.

## Data and privacy
- The client matters, people and private notes are fictional. The judgments are public court records.
- **Text copied from the dataset is left out of the run logs in the GitHub repository.** The logs record what each model was sent, so the originals hold long passages. Each passage of 200 or more characters from the court library, or 60 or more from the client records and benchmark cases, is replaced by a pointer to the record it came from. Shorter quotations stay.
- **Nothing is lost.** With your own copy of the dataset in place, `experiments/dataset_text.py restore` puts every passage back and checks each file against its fingerprint. Do this before scoring again. The submission ZIP has the full logs.
- Groq's saved error messages contained a private account ID. The published files show `org_HIDDEN` instead. Nothing else in the logs was changed.

## Reused work
- **Supplied:** the dataset, annotations, embeddings and benchmark checker.
- **Reused:** the libraries and models listed under Technologies.

## AI Tool Disclosure
Claude Code (Anthropic) was used extensively to generate and modify source code, tests and draft documentation based on my requirements, instructions, design decisions and feedback.

## My Contribution
I contributed to the design, direction, testing and evaluation of VAIDH, an Agentic AI-powered legal intelligence platform developed as part of the IIT Kanpur assignment. I defined requirements, directed the development of agent workflows, legal research, persistent memory and evaluation mechanisms, reviewed experimental findings, identified issues, requested corrections and validated the system's behaviour.
