# Which judgment did each followed citation lead to?

**Result: 16 of the 21 citations linked in the saved Task 1, Task 3 and story runs led to the wrong judgment.** For example, "Canara Bank v Debasis Das" opened "Canara Bank v P.R.N. Upadhyaya".

- `links.csv` lists every link, so anyone can check it by reading the two names.
- `summary.json` has the counts. Both files come from `python experiments/check_citations.py`, which makes no model calls.

## Cause
`resolve_case` in `backend/vaidh/corpus.py` links two cases when two words of their names agree. Common words such as "Singh" and "Punjab" count, so different cases can be linked. The cited case is usually not in the supplied library, and the app should then have said so.

## Effect on the results
- **Four Task 3 runs gave the model text from a wrong judgment:** `R01-adversarial-metadata`, `R02-adversarial-plain`, `R02-adversarial-metadata` and `R03-adversarial-plain`.
- In `R03-adversarial-plain` it caused problem 5 in `docs/TASK3_REVIEW.md`, a false comparison with Canara Bank v Upadhyaya.
- `R01-adversarial-plain` is not affected. Both of its links are right.
- "Citation links followed, 2 of 2" in the results only checks the two links expected for R01. It does not count wrong ones.

## Not fixed
The runs were made with this code, so the app was left as it is. Requiring both parties to agree would be the fix. It has not been built or tested.

## How a link was judged
A link counts as right only when both parties agree, ignoring common surnames and general words. The rule was written on 28 December 2026, after a wrong link was noticed. An AI wrote it and read all 21 pairs. No person has checked them.
