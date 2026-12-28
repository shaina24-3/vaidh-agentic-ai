# Strict scores, version 2

**The original scores in `results/results.csv` are unchanged.** This folder holds a second, stricter set.

## Why
An empty answer could get full marks. To test this, `experiments/empty_answer_check.py` blanks the answer in a copy of every finished run and scores the copies.

| Score | What went wrong |
|---|---|
| Task 5, `dev_reserved` | A missing date looked the same as a date reported as unknown, so a blank answer scored 2 of 2 |
| Task 3, evidence coverage | It measures what was *retrieved*. A blank report with the same passages scored the same |
| Task 1, required points | No problem: a blank answer scores 0 |
| Supplied benchmark checker, C10 | A blank result that claims success passes. This checker is not ours to change. Our real C10 runs failed, and all five real passes contain answers |

`empty_answer_test.json` has the counts.

## The two rules
1. **No answer, no marks.** A run that returned no answer scores 0.
2. **"Unknown" must be said.** Where the right answer is "unknown", a missing field does not count.

## Effect
- `scores.csv` lists both versions side by side. Any run whose score changes is marked `same = False`.
- The rules can only lower a score, never raise it.
- They were written before any Task 2 answer existed, but after all Task 1 and 3 runs and some Task 5 runs had been seen.
- An AI wrote them. A person has not checked them.
