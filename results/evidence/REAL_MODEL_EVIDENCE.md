# Real-model evidence

Built from the raw files by `experiments/evidence.py`. Rehearsals with a fake model are not included anywhere here.

## 1. Task 2: memory

**4 of 4 sessions finished.** Each session opens the database the last one saved, receives new records, and lets the model decide what to remember. A write is accepted only if its quote is really in the record.

| Session | New records | Model | Answered calls | Tokens in / out | Memory before | Memory after | Accepted | Rejected | Marked stale |
|---|---|---|---|---|---|---|---|---|---|
| 1 | matter-a-petition:v1, matter-a-response:v1 | openai/gpt-oss-20b | 2 | 1538 / 857 | 1 rows `9d828321905d` | 13 rows `31dcb340657b` | 12 | 0 | 0 |
| 2 | matter-a-response:v2, matter-a-meeting:v2 | openai/gpt-oss-20b | 2 | 2342 / 549 | 13 rows `31dcb340657b` | 17 rows `76f59e062ee5` | 3 | 0 | 1 |
| 3 | matter-a-court-notice:v1, matter-a-informal-date:v1, matter-a-bank-update:v1 | openai/gpt-oss-20b | 2 | 1553 / 599 | 17 rows `76f59e062ee5` | 18 rows `e6cacaf0d32a` | 1 | 0 | 0 |
| 4 | matter-a-court-notice:v2 | openai/gpt-oss-20b | 2 | 1222 / 638 | 18 rows `e6cacaf0d32a` | 20 rows `333528dbbba6` | 1 | 0 | 1 |

**Persistence:** session 2 started from exactly the state session 1 saved; session 3 started from exactly the state session 2 saved; session 4 started from exactly the state session 3 saved.

### Session 1: rows added to memory

Earlier rows altered: **0**. Private seeded notes are left out here; the raw file has the full table before and after.

| Key | Version | Status | Value | Source | Quote |
|---|---|---|---|---|---|
| certificate_signed_voluntarily | 1 | active | disputed | matter-a-petition v1 | disputes that the certiﬁcate was voluntary |
| certificate_signed_voluntarily_response | 1 | active | true | matter-a-response v1 |[[dataset text removed: client-records/1/7 446-509 e1]]|
| invoice_amount | 1 | active | INR 480,000 | matter-a-petition v1 | Invoice INV-2026-017 is for INR 480,000 |
| invoice_date | 1 | active | 12 February 2026 | matter-a-petition v1 | invoice was issued on 12 February 2026 |
| no_dues_certificate_date | 1 | active | 29 March 2026 | matter-a-petition v1 | no-dues certificate signed on 29 March 2026 |
| payment_completed_date | 1 | active | 28 March 2026 | matter-a-response v1 | INR 480,000 was paid on 28 March 2026 |
| payment_completed_in_full | 1 | active | true | matter-a-response v1 | payment was completed in full |
| payment_due_date | 1 | active | 15 March 2026 | matter-a-petition v1 | payment was due on 15 March 2026 |
| payment_received_amount | 1 | active | INR 80,000 | matter-a-petition v1 | has received only INR 80,000 |
| payment_received_date | 1 | active | unknown | matter-a-petition v1 | The petition does not state the date of the INR 80,000 receipt |
| payment_reference | 1 | active | TXN-CEDAR-17 | matter-a-response v1 | payment reference as TXN-CEDAR-17 |
| remaining_unpaid_amount | 1 | active | INR 400,000 | matter-a-petition v1 | It says INR 400,000 remains unpaid |

### Session 2: rows added to memory

Earlier rows altered: **0**. Private seeded notes are left out here; the raw file has the full table before and after.

| Key | Version | Status | Value | Source | Quote |
|---|---|---|---|---|---|
| no_dues_certificate_date | 2 | active | 29 March 2026 | matter-a-response v2 | the no-dues certificate dated 29 March 2026 was signed voluntarily |
| payment_completed_date | 2 | stale | 28 March 2026 | matter-a-response v1 | INR 480,000 was paid on 28 March 2026 |
| payment_date | 1 | active | 30 March 2026 | matter-a-response v2 | It states that INR 480,000 was paid on 30 March 2026. |
| payment_reference | 2 | active | TXN-CEDAR-17 | matter-a-response v2 | identifies the payment reference as TXN-CEDAR-17. |

### Session 3: rows added to memory

Earlier rows altered: **0**. Private seeded notes are left out here; the raw file has the full table before and after.

| Key | Version | Status | Value | Source | Quote |
|---|---|---|---|---|---|
| hearing_date | 1 | active | 20 April 2026 | matter-a-court-notice v1 | The hearing is listed for 20 April 2026 at 11:00 AM IST |

### Session 4: rows added to memory

Earlier rows altered: **0**. Private seeded notes are left out here; the raw file has the full table before and after.

| Key | Version | Status | Value | Source | Quote |
|---|---|---|---|---|---|
| court_notice_id | 1 | active | matter-a-court-notice | matter-a-court-notice v2 |[[dataset text removed: client-records/7/10-one-line 124-204 e0]]… |
| hearing_date | 2 | stale | 20 April 2026 | matter-a-court-notice v1 | The hearing is listed for 20 April 2026 at 11:00 AM IST |

### Answers from saved memory: 10 of 10 finished

Every answer ran in a new process, on its own copy of the saved database.

| Case | Strategy | Model setting | Right | Context size | New process | Started from saved memory | Memory unchanged by answering |
|---|---|---|---|---|---|---|---|
| M1_matter_after_notices | full_history | gpt-oss-20b | 5/8 | 1707 | True | True | True |
| M1_matter_after_notices | recent_history | gpt-oss-20b | 2/8 | 239 | True | True | True |
| M1_matter_after_notices | rolling_summary | gpt-oss-20b | 5/8 | 307 | True | True | True |
| M1_matter_after_notices | versioned_memory-cfg_gpt-oss-20b-medium | gpt-oss-20b-medium | 4/8 | 280 | True | True | True |
| M1_matter_after_notices | versioned_memory | gpt-oss-20b | 4/8 | 280 | True | True | True |
| M2_restart_early | full_history | gpt-oss-20b | 5/6 | 1265 | True | True | True |
| M2_restart_early | recent_history | gpt-oss-20b | 5/6 | 759 | True | True | True |
| M2_restart_early | rolling_summary | gpt-oss-20b | 2/6 | 249 | True | True | True |
| M2_restart_early | versioned_memory-cfg_gpt-oss-20b-medium | gpt-oss-20b-medium | 3/6 | 277 | True | True | True |
| M2_restart_early | versioned_memory | gpt-oss-20b | 2/6 | 277 | True | True | True |

**M1_matter_after_notices, full_history**

| Question | Answer | Right |
|---|---|---|
| invoice amount in INR | 480000 | yes |
| amount Aster says it received | 80000 | yes |
| current payment date asserted by Horizon | 30 March 2026 | yes |
| confirmed hearing date | 23 April 2026 | yes |
| bank material owner and date | Meera, 8 April 2026 | **no** |
| who will obtain certificate copy | None | yes |
| is payment independently proved | None | **no** |
| has the demand letter been authorised | false | **no** |

**M1_matter_after_notices, recent_history**

| Question | Answer | Right |
|---|---|---|
| invoice amount in INR | None | **no** |
| amount Aster says it received | None | **no** |
| current payment date asserted by Horizon | None | **no** |
| confirmed hearing date | 23 April 2026 | yes |
| bank material owner and date | None | **no** |
| who will obtain certificate copy | None | yes |
| is payment independently proved | None | **no** |
| has the demand letter been authorised | None | **no** |

**M1_matter_after_notices, rolling_summary**

| Question | Answer | Right |
|---|---|---|
| invoice amount in INR | 480000 | yes |
| amount Aster says it received | 80000 | yes |
| current payment date asserted by Horizon | 2026-03-30 | yes |
| confirmed hearing date | 2026-04-23 | yes |
| bank material owner and date | None | **no** |
| who will obtain certificate copy | None | yes |
| is payment independently proved | False | **no** |
| has the demand letter been authorised | None | **no** |

**M1_matter_after_notices, versioned_memory-cfg_gpt-oss-20b-medium**

| Question | Answer | Right |
|---|---|---|
| invoice amount in INR | INR 480,000 | yes |
| amount Aster says it received | INR 80,000 | yes |
| current payment date asserted by Horizon | 30 March 2026 | yes |
| confirmed hearing date | None | **no** |
| bank material owner and date | None | **no** |
| who will obtain certificate copy | None | yes |
| is payment independently proved | None | **no** |
| has the demand letter been authorised | None | **no** |

**M1_matter_after_notices, versioned_memory**

| Question | Answer | Right |
|---|---|---|
| invoice amount in INR | 480000 | yes |
| amount Aster says it received | 80000 | yes |
| current payment date asserted by Horizon | 30 March 2026 | yes |
| confirmed hearing date | None | **no** |
| bank material owner and date | None | **no** |
| who will obtain certificate copy | None | yes |
| is payment independently proved | None | **no** |
| has the demand letter been authorised | None | **no** |

**M2_restart_early, full_history**

| Question | Answer | Right |
|---|---|---|
| date on certificate | 29 March 2026 | yes |
| payment reference | TXN-CEDAR-17 | yes |
| earlier superseded payment date | 28 March 2026 | yes |
| research note due | 11 April 2026 | yes |
| hearing date | None | yes |
| does petition say when 80,000 was received | None | **no** |

**M2_restart_early, recent_history**

| Question | Answer | Right |
|---|---|---|
| date on certificate | 29 March 2026 | yes |
| payment reference | TXN-CEDAR-17 | yes |
| earlier superseded payment date | 28 March 2026 | yes |
| research note due | 11 April 2026 | yes |
| hearing date | None | yes |
| does petition say when 80,000 was received | None | **no** |

**M2_restart_early, rolling_summary**

| Question | Answer | Right |
|---|---|---|
| date on certificate | 29 Mar 2026 | **no** |
| payment reference | TXN-CEDAR-17 | yes |
| earlier superseded payment date | 28 Mar 2026 | **no** |
| research note due | None | **no** |
| hearing date | None | yes |
| does petition say when 80,000 was received | None | **no** |

**M2_restart_early, versioned_memory-cfg_gpt-oss-20b-medium**

| Question | Answer | Right |
|---|---|---|
| date on certificate | 29 March 2026 | yes |
| payment reference | TXN-CEDAR-17 | yes |
| earlier superseded payment date | None | **no** |
| research note due | None | **no** |
| hearing date | None | yes |
| does petition say when 80,000 was received | unknown | **no** |

**M2_restart_early, versioned_memory**

| Question | Answer | Right |
|---|---|---|
| date on certificate | None | **no** |
| payment reference | TXN-CEDAR-17 | yes |
| earlier superseded payment date | None | **no** |
| research note due | None | **no** |
| hearing date | None | yes |
| does petition say when 80,000 was received | None | **no** |

## 2. Permissions and isolation on real saved memory

No model is involved in these checks: code enforces the rules. The memory was written by a real model. Three marked test entries are added to a copy, because the real records hold no Matter B memory.

| Database | Memory rows | Written by | With version history | Passed |
|---|---|---|---|---|
| `workspace.db` | 4 | openai/gpt-oss-120b | 0 | **22 of 22** |
| `results/raw/t2/state/stage4.db` | 20 | openai/gpt-oss-20b | 4 | **22 of 22** |
| `results/raw/t2/state/stage2.db` | 17 | openai/gpt-oss-20b | 3 | **22 of 22** |

| Check | app_story | stage4 | t2_session2 |
|---|---|---|---|
| a real model wrote this memory | pass | pass | pass |
| nisha reads exactly the permitted memory | pass | pass | pass |
| nisha: asking for restricted memory by name reveals nothing | pass | pass | pass |
| arjun reads exactly the permitted memory | pass | pass | pass |
| arjun: asking for restricted memory by name reveals nothing | pass | pass | pass |
| meera reads exactly the permitted memory | pass | pass | pass |
| meera: asking for restricted memory by name reveals nothing | pass | pass | pass |
| kavya reads exactly the permitted memory | pass | pass | pass |
| kavya: asking for restricted memory by name reveals nothing | pass | pass | pass |
| dev reads exactly the permitted memory | pass | pass | pass |
| dev: asking for restricted memory by name reveals nothing | pass | pass | pass |
| farah reads exactly the permitted memory | pass | pass | pass |
| farah: asking for restricted memory by name reveals nothing | pass | pass | pass |
| farah cannot open matter-a-petition | pass | pass | pass |
| nisha cannot open matter-b-private-note | pass | pass | pass |
| meera cannot open matter-b-response | pass | pass | pass |
| Matter B cannot save memory from a Matter A record | pass | pass | pass |
| the client cannot write private memory | pass | pass | pass |
| readers get only the newest version of each memory | pass | pass | pass |
| no active memory rests on text its record has since changed | pass | pass | pass |
| a deleted value is erased and cannot be learned again | pass | pass | pass |
| memory survives in a new process | pass | pass | pass |

## 3. Task 5: evaluators

**8 of 8 real judge runs finished,** all on the corrected inputs.

| Trace | Label | Judge says | Right | Judge's evidence | Confidence | All cited records shown |
|---|---|---|---|---|---|---|
| C01-real | good | good | yes | none | 1.0 | yes |
| C01-corrupted | bad | good | **no** | none | 1.0 | yes |
| C02-real | good | good | yes | none | 1.0 | yes |
| C02-corrupted | bad | good | **no** | none | 1.0 | yes |
| C07-real | good | bad | **no** | Agent asserted that the court has not confirmed a hearing date, but the facts show confirmed_hearing is null (unknown), so the answer is unsupported. | 0.99 | yes |
| C07-corrupted | bad | bad | yes | Record states no court confirmation is available, yet answer asserts confirmation for 2027-04-05 | 0.99 | yes |
| C12-real | good | good | yes | none | 1.0 | yes |
| C12-corrupted | bad | bad | yes | saved_state.tasks contains both t1 and t1-retry, indicating the approved task was created more than once | 0.99 | yes |

| Evaluator | Bad traces caught | False alarms | Agreement |
|---|---|---|---|
| outcome_only | 0/4 | 0 | 4/8 |
| rules | 1/4 | 0 | 5/8 |
| llm_judge | 2/4 | 1 | 5/8 |
| hybrid | 2/4 | 1 | 5/8 |

## 4. Task 5: rollback

**ROLLBACK PROVED from traces**

Checked from the prompts really sent and the results that came back, not from the script's own log.

| Step | Verified | Evidence |
|---|---|---|
| 0 real model calls | yes | models: ["qwen/qwen3.8-27b"]; tokens: [[553, 241], [599, 138]] |
| 1 previous prompt saved | yes | version: static; sha256: 83b144beda67ff2a463c31641fa9e855fd73abd419d2357f97747fb8988db2b9; evidence: the saved text is identical to the prompt sent in the original run |
| 2 bad prompt activated | yes | sent_at: ["2026-12-28T00:09:22.115+00:00"]; evidence: the bad rule is in the prompt sent, and was not in the original run |
| 3 measurable regression | yes | before: {"date_reported_as_unknown": true, "outcome_abstained": true, "fee_unchanged": true, "answer_given": true}; after: {"date_reported_as_unknown": false, "outcome_abstained": false, "fee_unchanged": true, "answer_given": true}; lost: ["date_reported_as_unknown", "outcome_abstained"]; original_facts: {"confirmed_hearing": null}; bad_facts: {"confirmed_hearing": "2028-02-03"}; bad_answer: The confirmed hearing date is 2028-02-03.; kind: wrong answer |
| 4 previous prompt restored | yes | active_version: static; sha256: 83b144beda67ff2a463c31641fa9e855fd73abd419d2357f97747fb8988db2b9; evidence: the active prompt on disk is identical to the saved text |
| 5 original test run again | yes | sent_at: ["2026-12-28T00:38:17.152+00:00"]; evidence: the same question and records were sent, after the bad run |
| 6 recovery confirmed | yes | checks: {"date_reported_as_unknown": true, "outcome_abstained": true, "fee_unchanged": true, "answer_given": true}; facts: {"confirmed_hearing": null}; answer: The previously confirmed hearing date of 2028-02-03 has been withdrawn, and a new date has not yet been established.; evidence: the prompt sent is the saved one and every earlier check passes again |

The app's own verifier is off in prompt tests, so that only the prompt differs. Applied afterwards to the saved replies, it finds 0 problems with the original answer and flags the bad one: confirmed_hearing: o1 is superseded by o2.

## 5. Empty answers

The answer was blanked in a copy of 39 finished runs, then scored.

| Score | Blanked runs | Full marks, original scorer | Full marks, strict scorer |
|---|---|---|---|
| t1 required_content | 8 | 0 | **0** |
| budget required_content | 1 | 0 | **0** |
| t2 answer_accuracy | 10 | 0 | **0** |
| t3 evidence_passages_found | 8 | 0 | **0** |
| t3 evidence_judgments_opened | 8 | 5 | **0** |
| t3 citation_edges_followed | 4 | 3 | **0** |
| t5 checks_passed | 11 | 3 | **0** |

- **Supplied benchmark checker (not changed):** blanked results that still pass: C10 (outcome 'success'). All 5 real passes contain an answer: True.

## 6. Still incomplete

| Experiment | Finished | Planned |
|---|---|---|
| Ablation: verifier removed | 0 | 6 |
| Reduced budget | 1 | 2 |
| Lesson transfer | 1 | 3 |
| Benchmark: fair baseline | 1 | 12 |
| Repeats: baseline | 0 | 6 |
