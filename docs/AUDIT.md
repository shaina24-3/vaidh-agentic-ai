# Submission-readiness audit

Checked 28 December 2026. The app and the original results were not changed for this audit. Experiments stopped at 09:35 IST.

**All five tasks are built, but not all of them are fully validated.** Tasks 3 and 4 have every planned run. Tasks 1, 2 and 5 do not. The comparisons in Tasks 1 and 2 are finished, but the lesson test on an unfamiliar request, which both need, is not. No person has confirmed the legal findings.

**Pending report questions: Q4 and Q10.** Q4: lesson transfer finished 1 of 3 runs, so a lesson was written but never tested. Q10, in part: the fair benchmark, its repeats, the test without the verifier and the reduced budget did not finish. The full list is in [FINAL_REPORT.md](FINAL_REPORT.md), section 1.

## A, B and C. Implemented, tested and validated
- **A. Implemented:** the code exists.
- **B. Test-validated:** an automated test covers it with a **scripted** model. This proves the plumbing, not the reasoning.
- **C. Real-model validated:** it was measured with a **real** model and the raw run is saved. A finished run is not the same as a correct answer.

| Task | Feature | A. Implemented | B. Tested | C. Validated with a real model |
|---|---|---|---|---|
| 1 | Sequential, parallel and adaptive orchestration (`orchestrator.py`) | Yes | Yes | **Yes,** all three on both requests, one run each |
| 1 | Single-agent baseline | Yes | Yes | **Yes,** both requests, one run each (section D). Earlier runs had a harness fault and are not scored |
| 1 | Unfamiliar request with replanning | Yes | Yes | **No.** Its run belongs to the lesson test, which has not run |
| 2 | Four memory strategies (`memory.py`) | Yes | Partly | **Yes,** both cases, one run each. Versioned memory was not better: 6 of 14 answers right, against 10 for full history (section D) |
| 2 | Two model configurations | Yes | Dry run only | **Yes,** both cases, one run each: 2 of 6 and 4 of 8 at low reasoning effort, 3 of 6 and 4 of 8 at medium |
| 2 | Versions, deletion, visibility | Yes | Yes | **Yes.** 22 of 22 checks passed on copies of two databases written by real models, deletion included |
| 2 | Lesson transfer | Yes | Dry run only | **No.** 1 of 3. The model wrote a rule, but the runs without and with it did not happen |
| 3 | Single-pass, iterative and adversarial investigation (`investigate.py`) | Yes | Yes | **Yes,** 9 of 9. Legal correctness is not validated |
| 3 | Quote verifier | Yes | Yes | **Yes, with a known weakness** (below) |
| 4 | Reactive, proactive and adaptive workflow (`story.py`) | Yes | Yes | **Yes,** 6 of 6 |
| 4 | Exact approval, kill and recovery, no duplicates | Yes | Yes | **Yes,** 6 of 6 recovered, 0 duplicates |
| 5 | Static, manual and automatic prompts (`run.py`, `prompts.py`) | Yes | Dry run only | **Yes,** 12 of 12, one run each. All three prompts passed the first unfamiliar case, 4 of 4 checks. On the second, the automatic prompt passed 4 of 4 and the other two 3 of 4, but that does not show a better prompt (section D) |
| 5 | Regression check and rollback | Yes, in `rollback_check.py`. The first version never activated the bad prompt | Dry run only | **Yes,** one case, one attempt. All steps confirmed from the raw traces (`results/raw/t5_rollback/verification.json`). The bad prompt was written to fail that case |
| 5 | Four evaluators (`evaluators.py`) | Yes | Dry run only | **Yes.** 8 of 8. The AI judge caught 2 of 4 planted faults and failed 1 correct run |
| 5 | Benchmark adapters (`adapters/`, `case_engine.py`) | Yes | Yes | **Proposed yes; fair baseline no** |
| All | Web app and API | Yes | API yes | **Yes:** one real Command Center run |

## D. Findings read by hand
An AI assistant did this reading. **No person has confirmed any of it yet.**

### Task 1: one agent against several
| | Single agent | Each of the three multi-agent designs |
|---|---|---|
| Simple request: required points | 2 of 2 | 2 of 2 |
| Simple request: tokens | 1,396 | 5,572 to 6,961 |
| Complex brief: required points, as first scored | 3 of 6 | 5 of 6 |
| Complex brief: with short month names accepted | 5 of 6 | 5 of 6 |
| Complex brief: tokens, without the lost drafts | 3,701 | 7,917 to 8,604 |
| Complex brief: searched the judgments | **No,** and it cited a case that does not exist | Yes. They found nothing that applied and said so |

On the complex brief, all four missed the expected judgments on no-dues certificates. On the simple request, the single agent called Aster the payer, though Aster is the one owed. The scorer does not check that. This is one run per request, so **no claim that several agents beat one is supported.** Both sets of scores are in `results/rescoring/task1_dates`.

### Task 2: memory strategies
| Right answers | First case, as scored | First case, corrected | Second case, as scored | Second case, corrected | Context size, both cases |
|---|---|---|---|---|---|
| Versioned memory | 2 of 6 | 2 of 6 | 4 of 8 | 4 of 8 | 277, 280 |
| Rolling summary | 2 of 6 | 4 of 6 | 5 of 8 | 6 of 8 | 249, 307 |
| Recent history | 5 of 6 | 5 of 6 | 2 of 8 | 2 of 8 | 759, 239 |
| Full history | 5 of 6 | 5 of 6 | 5 of 8 | 6 of 8 | 1,265, 1,707 |

- **The hypothesis is not supported.** Versioned memory used far less context than full history but answered fewer questions. The rolling summary did better with about the same context.
- **No strategy gave an out-of-date answer,** so there is no sign that saving versions prevented one.
- **How a fact was lost:** an amended notice moved the hearing to 23 April. The old date was marked stale, but the model saved the notice's ID in place of the new date, so versioned memory answered "unknown".
- "Corrected" accepts short month names and the answer `false` for "no". Both sets are in `results/rescoring/task2_dates`.

### Task 3: six correctness problems
| Problem | Run |
|---|---|
| 1. A quote that contradicts its claim was accepted | `R01-single_pass-plain` |
| 2. The next sentence, which establishes duress, was missed | `R02-adversarial-plain`, `R02-iterative-plain` |
| 3. Payment direction reversed: Horizon *paid*, it did not *receive* | `R03-adversarial-plain` |
| 4. A disputed finding of duress was presented alone; the next sentence reports the opposite finding | `R01-iterative-plain` |
| 5. An irrelevant case was used as a comparison, because a citation had opened the wrong judgment | `R03-adversarial-plain` |
| 6. The paying party was described as the one in distress | `R02-adversarial-metadata` |

Task 3 can claim measured evidence coverage, **not** legal correctness. [TASK3_REVIEW.md](TASK3_REVIEW.md) covers every run.

Main classes: context omission (2 and 4), party or role confusion (3 and 6), contradictory evidence (1), retrieval failure (5).

**Citations often lead to the wrong judgment.** 16 of the 21 links in the saved runs are wrong, and four Task 3 runs gave the model text from a wrong judgment. The app links two cases when two words of their names agree, so "Singh" and "Punjab" are enough. It was not fixed, because the runs were made with this code. Every link is listed in `results/rescoring/citation_matches`.

### Task 4: measured and corrected scores
| | v1, measured | v2, exploratory |
|---|---|---|
| Adaptive, W2 needed actions found | 2/3 | 1/3 |
| Proactive, W2 proposals that were justified | 2/3 | 3/3 |
| Everything else | No change | No change |

**Neither version shows that one strategy is better overall.** v2 was written by an AI after seeing the results, so it may be biased. The reasons are in `results/rescoring/task4_v2/README.md`.

### Task 5: why the automatic prompt scored one more
On the second unfamiliar case, all three runs blocked the outdated approval, named the new owner and said in words that approval was needed again. Only the automatic prompt's run was marked `needs_approval`.

- **The reason is a field name.** After blocking an outdated approval, the code asks for a new one only if the model called the new date `proposed_date` or `hearing`. This run wrote `proposed_date`. The other two wrote `filing_deadline`, so no request was made and the run was reported as `success`.
- **The added instruction is about something else:** how to word an answer when a value is unknown.
- **The request itself was wrong.** It asked to approve a calendar reminder, not the task. The check looks only at the outcome, so it did not notice.
- So the extra point does not show a better prompt. The missed check in the other two runs is a weakness in the code.

### Scoring labels checked against the client records
| Labels | Justified by the records? | Weakness |
|---|---|---|
| Task 1 content | Yes: petition P1 to P3, response v1 R2 | Any one of three case names earns the authority point |
| Task 2 answers | Yes, all 14: petition, response, meeting M05 to M11, both court notices | Two answers match on a bare number ("10", "11"), so those need reading. **The scorer also rejects short month names** such as "29 Mar 2026". With them accepted, the rolling summary scores 4 of 6 on the first case, not 2 of 6, and no other strategy's score changes there. It also wants "no" and rejects `false`, which costs full history and the summary one answer each on the second case (`results/rescoring/task2_dates`) |
| Task 4 needed actions | Yes: meeting M04, M05, M08 to M11, both notices | **Keyword matching misjudged W2.** Proactive's comparison update is the first needed action, but was marked unneeded because a research note had taken the credit. v1 scores are kept; a separate v2 correction is in `results/rescoring/task4_v2` |
| Task 5 custom cases | Yes, all four follow from their own records | Small and written for this project. **On `dev_reserved` an empty answer scores 2/2,** so that pass is weak evidence |
| Task 5 evaluator traces | Yes: each corruption contradicts a supplied record | "Good" traces were chosen because the official checker passed them. The outcome-only evaluator cannot flag any of these traces, because none claims to have failed |

The label files are dated 03:33 and 03:34, before the first saved Task 4 run at 03:55. No label was changed after seeing results.

## E. Incomplete experiments
Nothing here may be reported as a result until it finishes.

| Experiment | Finished | What you cannot claim | What you can say |
|---|---|---|---|
| **Fair baseline** | 1 of 12, repeats 0 of 6 | That VAIDH beats a single agent | The proposed system passed 5 of 12 on its first pass. The assignment asks for 36 common-case runs; only 18 proposed and 1 fair baseline run exist |
| **Ablation** (verifier removed) | 0 of 6 | That the verifier improves results | It rejected bad evidence in all 6 C10 and C12 repeats. Without the ablation, its effect on scores is unknown |
| **Reduced budget** | 1 of 2 | That VAIDH works as well with fewer calls | On the simple request, a limit of 3 model calls made the code put off a step that had repeated work. The answer still got 2 of 2 points, with 3,572 tokens instead of 5,572. The complex request has not run |
| **Lesson transfer** | 1 of 3 | That a saved lesson helped another request | Shown the log of a run with a repeated step, the model wrote a rule about checking proof. It says nothing about the repeated step, and it is untested |

The fair baseline needed about 150 more requests, going by the call counts seen so far. The free quota gave roughly 25 per model before the deadline, so **it did not finish**. The first baseline (0 of 12) is kept, but its set-up was unfair and it must not be used as the comparison.

## Score check
The main scores were recounted from the raw files with separate code: **every one matched** `results.csv`. That covers benchmark passes, Task 1 content, Task 3 coverage and Task 4 duplicates. Three things need care:

- **"Calls" sometimes includes requests Groq refused.** Answered calls are: proactive W1 4 (shown as 8), adaptive W1 2 (4), proactive W2 2 (5), and Task 1 simple parallel 4 (5). These runs predate a counting fix. Tokens are not affected.
- **"Key judgments opened" counts evidence items, not judgments.** R01 has 6 items from 4 judgments; R02 has 4 items from 2.
- **C10 fails the official checker only on its count of model calls.** That was so in all four runs: the count reads 0 because it is lost when the worker is killed. The traces show the calls, and the reminder was saved exactly once each time. The failures stand as scored.

## Requirements
| Requirement | State | Evidence or gap |
|---|---|---|
| Real LLM, working UI, CLI adapters, isolated test state | Met | `results/raw`, 11 pages, `adapters/` |
| Permissions and matter isolation | Met | `policy.py`, `tools.py`, tests |
| Answer files kept from agents | Met | Blocked and tested; no saved prompt contains reference text (`experiments/leak_check.py`) |
| Access to all eight NLP outputs | Met | Tested; only citations and the two retrieval profiles were measured for benefit |
| Tokens and estimated cost | Met | Recorded per run; prices and their source are in `backend/vaidh/config.py` |
| **T1:** 3 to 4 approaches, two cases | Met | 8 of 8 valid runs, one each. Capability choice is scored for the multi-agent runs |
| **T1:** plan and preliminary brief | Partly | The story brief at E01 was cut short |
| **T1:** an unfamiliar request, replanning, asking or stopping | Partly | Replanning after a new record worked in benchmark case C01. The separate unfamiliar request has not run. The planner records its questions but does not stop to ask |
| **T2:** four strategies, two configurations, two cases | Met | 11 of 11 runs, one each. Versioned memory did not do better |
| **T2:** a selected lesson applied to an unfamiliar request | **Not met** | 1 of 3 runs. A rule was written but never tested |
| **T2:** restart, correction, restricted replies | Met | Story; the reply to Meera at E14 was wrong but leaked nothing |
| **T3:** 3 to 4 strategies on R01 and R02, both profiles | Met | Profiles compared for the adversarial strategy only |
| **T3:** claim support, false acceptance and rejection | Partly | Read by an AI; a person must confirm |
| **T4:** three strategies, two cases, fault recovery | Met | `results/raw/t4`. Precision and recall need the v1 and v2 note above |
| **T4:** timeliness | Partly | Processing time and proposals before a request are recorded |
| **T5:** three prompt conditions, two frozen stress cases | Met | 12 of 12 runs, one each. The one difference came from a field name (section D) |
| **T5:** 36 common-case runs | **Not met** | 18 proposed and 1 fair baseline |
| **T5:** evaluators, ablation, reduced budget | Partly | Evaluators done, 8 of 8. The other two did not finish |

## F. Known limitations
- Most cells are one run, so differences may be chance.
- The quote verifier checks that a quote exists, not that it supports the claim.
- Following a citation often opens the wrong judgment (section D).
- A worker that is killed loses its count of model calls. The action itself is recovered.
- Models differ between experiments and must not be compared across them. The first pass used gpt-oss-20b; the C10 and C12 repeats used Qwen.
- Saving and reusing a lesson is not proof of learning. That needs the with-and-without comparison, and even then one pair is weak evidence.
- Two story briefs (E01 and E03) were cut short and not rerun.
- Fixed rules handle approvals, status questions and reminder times. There is no login.

## Package
| Check | Result |
|---|---|
| Tests in the project | 40 of 40 |
| Tests in a separately extracted ZIP | 40 of 40, running its own code |
| `expected.json`, `reference_evidence.json` | Absent, by name and by content. No reference-only sentence appears anywhere in the ZIP |
| Keys, `.env`, databases, logs, personal paths | None. Only the blank `.env.example` |
| Supplied dataset in the repository | **None of its files. Copied text found on 28 December:** the raw run logs held long passages, including eight of the ten fictional client records in full. The repository copy now has pointers instead, and each log restores exactly (`experiments/dataset_text.py`). Short quotations stay. The ZIP includes the dataset and the full logs, so it should not be posted publicly |
| Private Groq account ID | **Found on 28 December in 16 raw files,** inside saved rate-limit messages. The ZIP and the repository copy now show `org_HIDDEN`. The local originals are unchanged, and the ZIP check now looks for it |
| Network access | The web page, API and search service listen on `127.0.0.1` only. **Fixed on 28 December:** other devices on the same network could open the web page. The pages checked held no matter data, and the API was not reachable |
| Unneeded files | Harmless: five unused starter icons in `frontend/public` and `frontend/AGENTS.md` |

A person must still do the handwritten report, the demo video and the submission form.
