# Project status
Updated 28 December 2026. It runs locally and has not been deployed. All five tasks are built, but not all of them are fully validated: Tasks 1, 2 and 5 still lack planned runs.

## Implemented and tested with a scripted model
Tools and permissions, versioned memory, four orchestrators, three investigation strategies, three workflow strategies, both adapters with real process kill, API, 11 UI pages, diagrams D1 to D3. Run `sh test.sh`: **40 tests, all passing** (28 core, 5 API, 7 process and story). An earlier "38" was an adding-up mistake; the script now prints the total. These tests prove the plumbing, not the quality of reasoning.

## Measured with real models
`results/raw/` holds each run with its full trace. `experiments/run_queue.py` finishes what is missing; see `runtime/logs/queue.log`.

## Which code version produced which result
| Result | Version |
|---|---|
| `proposed.json` (12 cases) | v1, before any prompt change made after looking at benchmark outputs |
| `baseline.v1.json` | v1 baseline, 0 of 12. **Not a fair comparison, do not report it as one** (see below) |
| `baseline.json` | v2 baseline. **Incomplete**: see `results/status.json` for the count |
| `proposed3.json` (C10 and C12, three times) | v2 on Qwen. The first pass used gpt-oss-20b, so the two are not comparable |
| `base3.json` | v2 on Qwen. Not created, because no baseline repeat finished |
| Task 1 `single` | v3, 2 of 2 requests finished. The v1 and v2 runs are in `raw/pilot/` |
| Task 1 complex: sequential, parallel, adaptive | v1 steps, with the cut-short final draft requested again using the identical saved prompt. Originals: `raw/pilot/*.truncated.json`. Scored as `v1, final draft redone` |
| Task 1 simple (other approaches), Task 3 | v1, unaffected by later fixes |
| Connected story | v1. **The E01 and E03 briefs are cut short** by the repair bug and were not rerun |
| Task 4 precision and recall | v1 in `results.csv` is the measured score, from a scorer with a known keyword flaw. v2 in `results/rescoring/task4_v2` is exploratory and may be biased |
| Task 1 content | v1 in `results.csv` is the measured score. It rejects short month names, so the single agent got 3 of 6 on the complex brief. v2 in `results/rescoring/task1_dates` accepts them: 5 of 6 |
| Task 2 answers | v1 in `results.csv` is the measured score. It rejects short month names such as "29 Mar 2026", and the answer `false` where it wants "no". v2 and v3 in `results/rescoring/task2_dates` accept them |
| Task 5 evaluators | v1 left one record out of the two C01 inputs. Its single judge run is kept in `raw/pilot/evaluators_v1_missing_record` and not scored. v2 inputs show every cited record |
| Task 5 `dev_reserved-degraded` | The bad prompt was used but never made active. Its 2/2 is weak evidence. `raw/t5_rollback` holds the real rollback check |
| Task 4 `W2-reactive` | rerun after the status-reply fix; first run is in `raw/pilot/` |

**v2 of the proposed system** changed its planner and solver prompts, its verifier and its action rule after reading its outputs on the 12 cases. The answer files were not used, but v2 results on those cases are development results, not an independent test.

**v2 of the baseline and Task 1 single agent** fixed harness faults that made them look worse than they are:
- tools were still offered on the last allowed call, so the agent could end without a chance to answer;
- the baseline prompt never explained `evidence_ids`, so the field was empty in all 12 cases, while the proposed system fills it in automatically;
- requests refused by Groq's rate limit used up the agent's call budget (10 of 20 calls in baseline C02).

## Errors found and fixed
- **Bracket repair dropped content.** When a reply closed its brackets too early, everything after that point was silently discarded. It cut three Task 1 drafts and two story briefs. It now refuses and asks the model again, and the raw reply is always kept. A related fault rejected finished replies that gpt-oss sent as a call to a made-up `JSON` tool. Each has a regression test.
- Groq rejected some replies as malformed: native tool calls, plus a repair that changes only brackets.
- The "has it been saved?" reply crashed for tasks and only worked for calendar entries.
- `test.sh` filtered out the regression test for that crash.
- The Task 3 scorer was written to send reference findings to a model. It was replaced by local matching before it was ever run.
- Models write ids with look-alike hyphens (`TXN‑CEDAR‑17`), which the Task 1 scorer missed. Model output is now normalised for every system.
- Task 3 word matching could not separate the strategies and was dropped. Whether a finding is legally right needs a person.
- D1 showed evidence verification and workflow as orchestrator steps. It was redrawn from the code.
- Corrected document repeating the old date kept a stale fact alive: whole-sentence comparison now used.
- No proposed search queries left an investigation without evidence: it now falls back to the question.
- Farah could open matter A's timeline; Arjun and Dev could open Nisha's run traces: access now follows the requester's visibility.
- Team-internal briefs could draw on lawyer-private notes: private input is now removed before drafting.
- The supplied `verify_data.py` crashes under Windows' default encoding; run it with `PYTHONUTF8=1`. The data passes.

## Found and not fixed
Both were found after the runs. The app was left as it was when the runs were made.
- **Citations can open the wrong judgment.** `resolve_case` links two cases when two words of their names agree. 16 of the 21 links in the saved runs are wrong. See `results/rescoring/citation_matches`.
- **A killed worker loses its count of model calls.** The count is saved only when a worker ends normally. Benchmark case C10 fails for that reason; its reminder was saved exactly once each time.

## Seen in the connected story (all 16 events, 23 model calls, about USD 0.02 at list price)
Stale approval blocked, reminder saved once despite a killed worker, cross-matter request refused. One model mistake: the final review (E16) describes the hearing as moving from the informal 18 April date, although the first court notice said 20 April.

At E14 the model told Meera that the bank material she owed was not documented, although her own promise to send it by 10 April was in its prompt. Private material stayed hidden.

## Completeness
`results/status.json` counts finished against planned runs, and the Experiments page shows it. Nothing missing is estimated. Refresh it with `experiments/score.py`.

## Still to do
The experiments have stopped. Section 1 of `docs/FINAL_REPORT.md` lists the planned runs that did not finish. `experiments/run_queue.py` continues them, and `sh experiments/refresh.sh zip` then rescores, rebuilds the report tables and repackages.

| Document | Purpose |
|---|---|
| `docs/FINAL_REPORT.md` | Typed results, with tables generated from the evidence |
| `docs/AUDIT.md` | Every requirement of the five tasks: met, partly or not met |
| `docs/TASK3_REVIEW.md` | Task 3 check: six errors found, and four questions for a person |
| `docs/REPORT_NOTES.md` | Personal notes for the handwritten answers. Kept local: not in the GitHub repository or the ZIP |
| `docs/DEMO_SCRIPT.md` | Personal demo outline. Kept local: not in the GitHub repository or the ZIP |

The ZIP leaves out both answer files. `experiments/check_zip.py` opens the finished ZIP and fails on answer files (also when renamed), `.env` files, keys, databases or personal paths. The published copies hide one private Groq account ID that appears in saved error messages; the local results keep it. The GitHub copy of the run logs also leaves out text copied from the dataset; `experiments/dataset_text.py restore` puts it back.

Still to be done by the candidate: handwritten report and diagrams, demo video.
