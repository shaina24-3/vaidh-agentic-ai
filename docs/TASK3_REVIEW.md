# Task 3: review of all nine investigation runs

**Who did this review:** an AI assistant that read the supplied sources. It is **not** a legal opinion and no person has confirmed it yet. The runs and their scores were not changed, and no failure below was turned into a success.

**Overall:** 9 of 9 runs finished. They contain 18 claims and 18 quotes, and all 18 quotes really occur in their sources. **Six correctness problems were found even so.** The verifier checks that a quote exists. It does not check that the quote supports the claim, or what the next sentence says.

**Added on 28 December, 07:50:** the app often follows a citation to the wrong judgment. This caused problem 5, and four of the nine runs read text from such a judgment. See [the last section before the run-by-run tables](#citations-that-led-to-the-wrong-judgment).

## Correctness problems

| # | Run | Problem | What it means |
|---|---|---|---|
| **1** | `R01-single_pass-plain`, claim 2 | **Contradictory quote accepted.** The claim says a certificate may bar claims. The quote says a court cannot reject an acceptable claim just because a certificate was issued. | A false acceptance by the verifier |
| **2** | `R02-adversarial-plain`, `R02-iterative-plain` | **Duress missed.** They use a court example as a settlement made despite financial difficulty. The next sentence says it was not voluntary but under duress. | Cutting a passage short reversed its meaning |
| **3** | `R03-adversarial-plain`, missing evidence | **Payment direction reversed.** It asks for proof that Horizon *received* INR 480,000. Horizon says it *paid* Aster. | The team could ask for the wrong record |
| **4** | `R01-iterative-plain`, claim 2 | **Disputed finding presented alone.** It relies on an arbitrator's finding of duress. The next sentence says the High Court found the opposite. | Same cause as problem 2. The rule has support elsewhere, in Boghara |
| **5** | `R03-adversarial-plain`, changes | **False comparison.** It likens missing payment proof to Canara Bank v Upadhyaya. The missing records there were Reserve Bank circulars about interest rates. | The app had opened the wrong judgment for a citation, and it was used as support |
| **6** | `R02-adversarial-metadata`, missing evidence | **Roles confused.** It describes the *paying* party as the one in distress. In the court's examples it is the claimant, who is owed money. | The enquiry looks for the wrong facts |

Problems 1 to 3 were found first. Problems 4 to 6 were found when the text around every quote was read.

## The six failures in detail

Positions in brackets are character positions in the supplied text of each judgment. **Primary** is the first thing that went wrong. **Secondary** is what followed from it.

| # | Primary class | Secondary class | Had the run opened the right source? |
|---|---|---|---|
| 1 | **Contradictory evidence** | Unsupported conclusion | Yes |
| 2 | **Context omission** | Incorrect legal interpretation | Yes, but the passage stopped one sentence too early |
| 3 | **Party or role confusion** | None | Yes, both responses were available |
| 4 | **Context omission** | Unsupported conclusion | Yes, but the passage stopped one sentence too early |
| 5 | **Retrieval failure** | Incorrect legal interpretation | No. A citation was linked to the wrong judgment, which was then misread |
| 6 | **Party or role confusion** | None | Yes |

**Only problem 5 begins with a retrieval failure.** It was first classed as an incorrect legal interpretation. The class was changed on 28 December, when the wrong link behind it was found.

### 1. The quote contradicts the claim
- **Run:** `R01-single_pass-plain`, claim 2, marked "supported".
- **Claim:** a certificate "may bar further claims if voluntarily given and without prejudice".
- **Source:** Kalathia, para 9(i) [passage 13600–15600].
- **Quoted text:** if there is an acceptable claim, "the court cannot reject the same" because of the certificate.
- **Text around it:** before it, para 26 of Boghara says a discharge must be "validly and voluntarily executed". After it, para 9(iii) says a party with adequate material is not barred merely by "without prejudice" wording or a certificate.
- **Why it fails:** the quote and para 9(iii) both point against the claim. The Boghara text before it could support the "voluntary" part, but the run did not cite it.

### 2. The sentence establishing duress was missed
- **Runs:** `R02-adversarial-plain` and `R02-iterative-plain`, claim 1.
- **Position taken:** the example shows a settlement carried out despite financial difficulty.
- **Source:** Boghara, example (iv) [passage 62560–62992].
- **Quoted text:** "Being in financial difficulties, the claimant agrees to the demand".
- **Next sentence, not in the passage:** the settlement "is not voluntary but under duress, compulsion and coercion".
- **Following example (v), also not opened:** a settlement is binding where the decision was the claimant's "free choice", even with financial compulsion.
- **Why it fails:** example (iv) is a settlement that did *not* stand. The final answer, "not necessarily", is still consistent with example (v), but these runs did not have that evidence.

### 3. The payment direction is reversed
- **Run:** `R03-adversarial-plain`, missing evidence, item 1.
- **Text:** "Bank statement showing receipt of INR 480,000 by Horizon Assemblies".
- **Source:** Horizon's response v2, R2: it says INR 480,000 "was paid" on 30 March 2026.
- **Text around it:** R1 shows Horizon answering Aster's invoice, so Horizon is the payer. R4 says the response contains no bank statement.
- **Why it fails:** the useful record would show Aster *receiving* the money, or Horizon *sending* it. The run's own "competing" view states the direction correctly.

### 4. A disputed finding was presented as settled
- **Run:** `R01-iterative-plain`, claim 2, marked "supported".
- **Claim:** a certificate issued under duress does not bar later claims.
- **Source:** Kalathia, quoting Ambica Construction para 17 [passage 11705–12281].
- **Quoted text:** the first arbitrator found the certificate was given "under coercion and duress".
- **Next sentence, not in the passage:** the Calcutta High Court concluded it was **not** given under coercion and duress.
- **Further on, paras 18 and 19:** the Supreme Court accepted that the contractor had a genuine claim, because such a clause is not "an absolute bar". The text supplied here does not rest that on duress.
- **Why it fails:** the passage reports one side of a disputed fact. **The claim has support elsewhere:** Boghara para 26 states it directly. This is an AI's reading, not a legal opinion. The fault is in the evidence, not the rule.

### 5. An irrelevant judgment was used as a comparison
- **Run:** `R03-adversarial-plain`, changes, item 2.
- **Text:** compares the missing payment proof with "the inability of a bank to produce records".
- **Source:** Canara Bank v P.R.N. Upadhyaya [passage 13514–14356].
- **Why it was opened:** the judgment being followed cites a different case, Canara Bank v Debasis Das (2003) 4 SCC 557. That case is not in the supplied library. The app opened this one because both names contain "Canara" and "Bank".
- **What the passage says:** Reserve Bank "circulars/notifications/directions" were not shown to an earlier bench.
- **Text around it:** both sides of the passage are about the interest rate on loans to landlords.
- **Why it fails:** the missing papers were regulatory circulars, not proof that a payment was made.

### 6. The paying party is described as the one in distress
- **Run:** `R02-adversarial-metadata`, missing evidence, item 1.
- **Text:** looks for judgments where "the paying party was in financial distress".
- **Source:** Boghara, examples (iv) and (v). In both, the *claimant* is under pressure.
- **In this matter:** Aster claims to be owed money and says it signed under pressure (petition, P3). Horizon is the payer.
- **Why it fails:** the enquiry would look for the wrong party's circumstances.

- **A separate gap, not counted as an error:** no R02 run opened example (v), the passage that best supports its answer.
- The classes were assigned by an AI. A person should confirm them.

## Citations that led to the wrong judgment
**16 of the 21 citations linked in the saved Task 1, Task 3 and story runs led to the wrong judgment.** None of those 16 cited cases is in the supplied library, so the app should have reported them as missing.

- **Cause:** the app links two cases when two words of their names agree. "Singh" and "Punjab" are enough.
- **Runs that read text from a wrong judgment:** `R01-adversarial-metadata`, `R02-adversarial-plain`, `R02-adversarial-metadata` and `R03-adversarial-plain`. In R03 it led to problem 5.
- **Not affected:** `R01-adversarial-plain`, where both links are right, and the four runs that do not follow citations.
- **Not fixed.** The runs were made with this code, so the app was left as it is.

`results/rescoring/citation_matches/links.csv` lists every link, so the names can be compared by reading.

## Run by run

Case names: **Kalathia** is R.L. Kalathia v State of Gujarat. **Boghara** is National Insurance v Boghara Polyfab. **Reshmi** is N.T.P.C. v Reshmi Constructions. Numbers in brackets are character positions in the supplied text.

**R01 asks:** does a no-dues certificate always end any further payment claim?

| Run and claim | Source and passage | Does nearby text change it? | Does the claim follow? | Parties and payment |
|---|---|---|---|---|
| **single pass**, 1: "always" is unsupported | Kalathia [15300–17300]: even after a discharge voucher, a party "is not barred from claiming" with adequate materials | No | **Yes** | Correct |
| **single pass**, 2: may bar if voluntary and "without prejudice" | Kalathia [13600–15600]: "the court cannot reject the same" because of a certificate | It confirms the opposite; para 9(iii) says "without prejudice" wording does not itself bar a claim | **No** (problem 1) | Correct |
| **iterative**, 1: "always" is unsupported | Kalathia [14374–14964], para 9(i) | No | **Yes.** The clearest support in any run | Correct |
| **iterative**, 2: a certificate under duress does not bar claims | Kalathia [11705–12281], quoting Ambica: the first arbitrator found "coercion and duress" | **Yes.** The High Court then found the opposite | **Not from this passage** (problem 4). Boghara discusses the rule directly | Correct |
| **iterative**, 3: a voluntary full discharge can bar claims | Boghara [30643–31366]: the signer "cannot thereafter make any fresh claim" | It limits this to vouchers "validly and voluntarily executed", which the claim includes | **Yes** | Correct |
| **adversarial, plain**, 1: "always" is unknown | Kalathia [10683–11532] | It is a **railway contract clause** being quoted, not the court's view | Status is cautious, but the "competing" view wrongly treats the clause as an authority | Correct |
| **adversarial, plain**, 2: may not bar without a full discharge | Boghara [44691–45254], Reshmi [18658–19411], Reshmi [16575–16967] | Boghara adds that there was no full discharge in that case, which fits | **Partly.** The first two repeat one earlier quotation about a final bill. The third is about the arbitration clause | Correct |
| **adversarial, metadata**, 1: "always" is unsupported | The same railway clause | As above | **Conclusion yes, cited quote no.** Two Boghara passages it mentions but does not quote support it better | Correct |

**Conclusion on R01:** rejecting "always" is supported by Kalathia and Boghara. The more detailed claims need care, for the reasons above.

**R02 asks:** does financial difficulty necessarily invalidate every full and final settlement?

| Run | Source and passage | Does nearby text change it? | Does the claim follow? | Parties and payment |
|---|---|---|---|---|
| **single pass** | Boghara [57800–59800]: insisting on undated certificates is "unfair, irregular and illegal" | No | **Weakly.** The passage criticises a practice; it does not test the "necessarily" rule | Speaks of the claimant's "inability to pay", although the claimant is the one owed |
| **iterative** | Boghara [62560–62992], example (iv) | **Yes, decisively** | **No** (problem 2) | Correct |
| **adversarial, plain** | The same example (iv) | **Yes, decisively** | **No** (problem 2). It does note that the passage lacks the court's reasoning | Correct |
| **adversarial, metadata** | No quote for its claim. Discusses Boghara [58692–59050], a court weighing evidence of coercion | No | **Partly.** The Boghara point is relevant. Another passage is only case history, and a third is about when a dispute exists | **Roles confused** (problem 6) |

**Conclusion on R02:** the answer "not necessarily" looks right, because Boghara example (v) treats a settlement as binding where the choice was free. **No run found that example.** They reached a plausible answer without the evidence that best supports it.

**R03 asks:** what changed, what is still disputed, and what is not yet authorised? Its sources are client records, not judgments.

| Claim | Passage | Does the claim follow? | Parties and payment |
|---|---|---|---|
| 1. Date corrected from 28 to 30 March | Response v2, R2 | **Yes,** but the quote shows only the new date. R5 states the correction | Correct |
| 2. Aster says INR 80,000 received, 400,000 unpaid | Petition, P2 | **Yes** | Correct |
| 3. The certificate's voluntariness is disputed | Petition P3, Response v2 R3 | **Yes** | Correct |
| 4. Bank proof is missing (uncertain) | No quote | **Yes,** consistent with R4 and the bank update | Correct here, reversed in the enquiry list (problem 3) |
| 5. A readable certificate is missing (uncertain) | No quote | **Yes,** consistent with the meeting, M09 to M11 | Correct |
| 6. The demand letter is not authorised | Meeting, M11 | **Yes** | Correct |

**Conclusion on R03:** the summary matches the client records and does not treat the corrected date as proof of payment. The enquiry list needs problems 3 and 5 fixed before anyone uses it.

## Needs a person's decision
1. Do you agree with the six problems?
2. Is "not necessarily" the right answer for R02, with examples (iv) and (v) as its basis?
3. How much weight can a contract clause quoted in a judgment carry?
4. Do passages about arbitration clauses and final bills help a claim about a no-dues certificate?

## What this means
- `results/results.csv` measures evidence coverage. It does **not** measure legal correctness.
- Problems 2 and 4 share one cause: passages end too early. Always including the next sentence, and checking that a quote supports its claim, are the most useful next fixes. So is linking a citation only when both party names agree. **None of these has been built or tested.**
