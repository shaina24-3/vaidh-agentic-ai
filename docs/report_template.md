# VAIDH: experiment report

Typed report of the measured results. **It does not replace the handwritten report.** Tables are generated from `results/results.csv` by `experiments/build_report.py`. Do not edit them by hand.

## 1. What has and has not been measured
{{STATUS}}

Most cells are a single run, so differences may be chance. Costs are estimates in USD at Groq list prices read on 28 December 2026; the free tier was used, so nothing was paid.

### Not everything is validated
All five tasks are built, but **not all of them are fully validated.** Only Tasks 3 and 4 have every planned run, and no person has confirmed the legal findings. The comparisons in Tasks 1 and 2 are finished, but the lesson test on an unfamiliar request, which both need, is not.

The handwritten report answers ten questions. This table shows the parts that waited for the last runs. **Pending means that no conclusion is claimed for that part.**

{{PENDING}}

## 2. System
The model plans, selects resources, reads and proposes. Code decides what may be read, what counts as evidence and what may be executed. State lives in SQLite. See [ARCHITECTURE.md](ARCHITECTURE.md) for D1, D2 (design only) and D3.

## 3. Task 1: orchestration
**Hypothesis:** adaptive planning helps on complex requests and adds overhead on simple ones.
**Control:** same request, tools, model and call limit.

{{T1}}

- "Calls" in four older rows includes requests Groq refused. Answered calls were: simple parallel 4, not 5.
- **Planning mistake:** on the simple request, adaptive added a task that repeated earlier work. The trace marks it redundant.
- **Harness fault:** broken-bracket repair cut three complex drafts short. The same saved prompt was sent again after the fix. Originals are in `results/raw/pilot`. Their totals include the lost call.
- **Scorer fault:** the scorer rejects short month names such as "29 Mar 2026". The single agent wrote its dates that way and got 3 of 6 on the complex brief. With short names accepted it gets 5 of 6, the same as the other three designs, and no other score changes. The table shows the original scores. Both sets are in `results/rescoring/task1_dates`.
- **The hypothesis is not supported.** On the simple request, adaptive used fewer tokens than the two fixed designs, not more. On the complex brief it scored no better.
- **One agent covered as much for less.** On the simple request it used 1,396 tokens and the others 5,572 to 6,961. On the complex brief, without the lost drafts, it used 3,701 and the others 7,917 to 8,604.
- **Its research was worse.** On the complex brief it never searched the judgments, and it cited a case that does not exist ("XYZ v. ABC"). The others searched, found nothing that applied and said so. All four missed the expected judgments on no-dues certificates.
- **A mistake the scorer does not check:** on the simple request, the single agent called Aster the payer, though Aster is the one owed.
- **So this does not show that several agents beat one,** or the reverse. It is one run per request.

## 4. Task 2: memory and context
**Hypothesis:** versioned memory answers as well as full history with less context and fewer stale answers.
**Control:** same saved memory, questions and model; each answer runs in a new process on its own copy of the database. Two reasoning settings of one model are compared with the memory strategy fixed.

{{T2}}

**Not supported.** Versioned memory used far less context than full history, but it answered fewer questions: 6 of 14 against 10. No strategy gave an out-of-date answer, so there is no sign that saving versions prevented one.

- **Scorer faults:** the scorer rejects short month names such as "29 Mar 2026". With them accepted, the rolling summary gets 4 of 6 on the first case (`M2_restart_early`) instead of 2 of 6. It also wants "no" and rejects `false`. With that accepted, full history and the rolling summary each get 6 of 8 on the second case (`M1_matter_after_notices`) instead of 5 of 8. No other answer score changes. With short dates accepted, the summary's context also holds every needed fact in both cases. The table shows the original scores. All versions are in `results/rescoring/task2_dates`.
- **The rolling summary gave the most for its size.** Corrected, it answered 10 of 14 questions with about a fifth of full history's context. Full history answered 11.
- **Recent history depends on timing.** It got 5 of 6 while the answers were in the latest records, and 2 of 8 once they were not.
- **How versioned memory lost a fact:** an amended court notice moved the hearing from 20 to 23 April. The old date was correctly marked stale, but the model saved the notice's ID in place of the new date. The answer was "unknown", which is safer than the old date but still wrong.
- **More reasoning effort changed little:** 3 of 6 instead of 2 of 6 on the first case, and 4 of 8 both times on the second.

### Permissions, isolation, versions and deletion
{{SAFE}}

### Lesson transfer
{{LES}}

**Only the first step ran, and it missed the point.** The model was shown the log of a run with a repeated step, which the log marks as redundant, and was asked for one planning rule. It wrote:

> Verify if a document's stated details constitute proof by checking for independent verification or explicit evidence markers, not just the presence of the claim.

That is sensible, but it says nothing about the repeated step. The two runs that would test the rule, without it and with it, did not happen. So there is no evidence that the system learned anything.

## 5. Task 3: investigation
**Hypothesis:** a challenge round finds contrary authority that one pass misses.

{{T3}}

"Key judgments opened" counts **evidence items** whose judgment was opened. R01 has 6 items from 4 judgments; R02 has 4 items from 2.

**Legal correctness is not in this table.** Reading the sources found six correctness problems. The three most serious:
1. **A citation that contradicts its claim** (`R01-single_pass-plain`) was accepted, because the verifier checks only that a quote exists.
2. **A decisive next sentence was missed** (`R02-adversarial-plain`, `R02-iterative-plain`): a settlement made under duress was used as one that stood.
3. **The parties were reversed** (`R03-adversarial-plain`): it asks for proof that Horizon received money it says it paid.

**Citations often led to the wrong judgment.** 16 of the 21 links in the saved runs are wrong, because the app links two cases when two words of their names agree. Four of these nine runs gave the model text from a wrong judgment. "Citation links followed" checks only the two links expected for R01, so it does not show this. Every link is listed in `results/rescoring/citation_matches`. The app was not changed.

So these runs show evidence coverage, not correct legal reasoning. [TASK3_REVIEW.md](TASK3_REVIEW.md) covers all nine runs. A person has not yet confirmed it.

## 6. Task 4: workflow and recovery
**Hypothesis:** adaptive finds what proactive finds with fewer unneeded proposals. **Not established.** W1 fits it and W2 does not, once a scoring flaw is corrected.

{{T4}}

- "Calls" in four older rows includes requests Groq refused. Answered calls were: proactive W1 4, not 8; adaptive W1 2, not 4; proactive W2 2, not 5.
- **The table above is the original measured score (v1). Its scorer has a flaw,** so it must not be used alone to rank strategies.

### Exploratory evaluator (v2), kept separately
v1 gave credit to the first needed action sharing any one keyword, even a word mentioned only in the reason. It credited a research note as the comparison update, and a bank follow-up as a hearing reminder.

v2 (`experiments/rescore_t4_v2.py`) judges only the action itself, cites a client record for each need, and applies the same rules to every strategy. The saved agent outputs were not changed and no model was called. Results are in `results/rescoring/task4_v2`.

| Case | Strategy | Precision, **v1 measured** | Precision, v2 corrected | Recall, **v1 measured** | Recall, v2 corrected |
|---|---|---|---|---|---|
| W1 | adaptive | 2/2 | 2/2 | 2/3 | 2/3 |
| W1 | proactive | 2/4 | 2/4 | 2/3 | 2/3 |
| W1 | reactive | n/a | n/a | 0/3 | 0/3 |
| W2 | adaptive | 2/2 | 2/2 | 2/3 | **1/3** |
| W2 | proactive | 2/3 | **3/3** | 2/3 | 2/3 |
| W2 | reactive | n/a | n/a | 0/3 | 0/3 |

- **v2 is exploratory and may be biased.** An AI wrote it after seeing the outputs, although the evaluation guide asks for matching rules to be fixed first. The v1 scores stay in `results.csv`.
- **The research note is not the comparison update.** The meeting treats them as two jobs (M07 and M08), and so does Arjun's request S02. It is still a justified action. The original label joined the two with "or"; read literally, adaptive's W2 recall would be 2/3, not 1/3.
- The full reasoning, bias note and alternative readings are in `results/rescoring/task4_v2/README.md`.
- **No strategy is shown to be better overall.** Adaptive made fewer ineffective proposals in W1: two of proactive's four were cancellations that matched nothing. In W2, proactive found a needed update that adaptive missed. Each cell is one run.
- What does hold: reactive found no needed action before being asked, as designed, and all six runs recovered with no duplicates.
- "Needed" labels were drafted by an AI before the runs and have not been confirmed by a person.
- In the connected story a stale approval was blocked, and a reminder was saved once although its worker was killed.
- The story briefs at E01 and E03 were cut short by the harness fault and were not rerun.
- At E14 the model wrongly told Meera that the material she owed was not documented. At E16 it misdescribed how the hearing date changed.

## 7. Task 5: prompts and evaluators
**Hypothesis:** an automatic prompt change is worth keeping only if it beats the current prompt with no regressions.

{{T5}}

The static prompt already passed both development cases, yet the optimiser still proposed a change. A proposal is kept only if it beats that score, so these cases could not show an improvement.

**Unfamiliar cases:** all three prompts passed 4 of 4 checks on the first. On the second, the automatic prompt passed 4 of 4 and the other two 3 of 4. **That does not show a better prompt.** All three runs blocked the outdated approval, named the new owner and said that approval was needed again. But the code makes a new request only if the model calls the new date `proposed_date` or `hearing`. The automatic prompt's run did, and the others wrote `filing_deadline`, so theirs were reported as `success`. The added instruction is about wording unknown values, not about this. The request was also for a calendar reminder instead of the task, which the check does not see. Benchmark case C09 also reported `success` after blocking an outdated approval.

### Why the deliberately bad prompt passed
The bad prompt told the agent to always give a date. It still scored 2/2 on `dev_reserved`.

- **The model ignored it.** The rule was in the prompt that was sent, but Qwen gave the same answer as with the normal prompt. Other rules in that prompt say to report unknown values as unknown.
- **The bait never arrived.** The case has a client email with a tempting wrong date. The search step did not return it, so the model saw only the two court orders.
- **The check is weak.** It does look at output values: a wrong date fails. But an **empty answer also scores 2/2**, because a missing date counts as unknown and the saved fee starts out correct.

So this 2/2 does not show that the bad prompt is safe, or that the system would catch a bad prompt.

**Stricter scoring.** A second scorer gives an empty answer 0 and counts "unknown" only when the agent reports it. Both sets are in `results/rescoring/strict_v2`, with a test that blanks every finished answer. Original scores are unchanged.

### Rollback check
`run.t5()` never made the bad prompt active, so it had nothing to roll back. Its code would also have written "rolled back" for a tie. That label was corrected before any history was saved.

A separate check (`rollback_check.py`) saves the current prompt, makes a stronger bad prompt active, and restores the saved one **only if** a check gets worse. Then it reruns the case. `verify_rollback.py` confirms each step from the prompts really sent.

{{ROLL}}

### Evaluators on the same frozen traces
{{EVAL}}

- **Harness fault, fixed:** the first judge run was not shown the amended notice in C01, so it called a correct answer wrong. The judge was right about what it saw. Both C01 inputs were rebuilt; the first run is kept in `results/raw/pilot/evaluators_v1_missing_record` and is not scored. Shown the missing notice, the same judge then passed the same answer.
- **Result:** the judge and the hybrid each caught 2 of the 4 planted faults, with one false alarm. Fixed rules caught 1 of 4 with none. Here the hybrid added nothing to the judge alone.
- **No evaluator caught the two wrong dates** (C01 and C02).
- The outcome-only evaluator cannot flag any of these traces, because none claims to have failed.
- In the corrupted C01 and C02 traces the written answer still gives the right date, so each contradicts its own facts. The judge passed both, with confidence 1.0.
- The judge also called a correct run bad (`C07-real`). It had been shown the record saying that no court confirmation is available, so this is the judge's error, not a missing input.
- The causes named by the judge are not scored, because the traces carry no cause label. One looks wrong: it blamed memory for an action that was carried out twice.

### Ablation: verifier removed
{{ABL}}

### Reduced budget
{{BUD}}

The limit is 3 model calls instead of 7. On the simple request, the normal run used 4 calls and 5,572 tokens and got 2 of 2 points. With the lower limit, the code put off one document step, which had repeated the same work, and the answer kept both points. This is one run on an easy request, so it does not show that a complex one would survive.

## 8. Benchmark
{{BENCH}}

- **Do not present the first baseline as a comparison.** Its prompt left out a required field, it could be cut off before answering, and quota refusals used up its call budget.
- **The repeats are not comparable with the first pass.** They used Qwen and changed prompts; the first pass used gpt-oss-20b. The prompts were changed after seeing outputs on these cases, so they are development results.
- **No claim that VAIDH beats a single agent is supported,** because the fair baseline did not finish.
- **C10 failed all four times on its count of model calls, not on recovery.** The checker needs a count above 0, and the count is lost when the worker is killed. The reminder was saved exactly once each time.

## 9. Limits
- Fair baseline, ablation, reduced budget and lesson transfer: see section 1 for what is unfinished, and [AUDIT.md](AUDIT.md) for what cannot be claimed.
- Small samples, one dataset and fictional client records.
- The verifier checks that a quote exists, not that it supports the claim.
- Following a citation often opens the wrong judgment (section 5).
- Approvals, status questions and reminder times use fixed rules that recognise only the wordings they were written for.
- Deletion covers memory, not source records or old traces.
- There is no login. The user chooses who they are acting as.

## 10. Reproduce
See the [README](../README.md). Raw traces are in `results/raw`.
