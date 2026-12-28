# Task 2 scores with two scorer faults corrected

**The original scores (v1) in `results/results.csv` are unchanged.** Show these beside them, never in place of them.

| Version | Change | When the rule was fixed |
|---|---|---|
| v2 | A short month name counts: "29 Mar 2026" is accepted like "29 March 2026" | 07:50 on 28 December 2026, after the first case had been read and before any second-case answer existed |
| v3 | v2, and the answer `false` counts as "no" | 08:29, after three of the five second-case answers had been read, because of one of them |

- **First case:** only the rolling summary changes, under v2. Its answers go from 2 of 6 to 4 of 6, and the needed facts kept in its context from 1 of 3 to 3 of 3.
- **Second case:** full history and the rolling summary each go from 5 of 8 to 6 of 8, under v3. Full history answered `false` when asked if the demand letter had been authorised, and the summary answered `False` when asked if payment was independently proved. Both are correct, but the scorer wants "no" or "not". Under v2 the summary's context also keeps 4 of 4 needed facts, not 2.

`scores.csv` lists all three versions side by side, with a fingerprint of each raw file. It comes from `python experiments/rescore_t2_dates.py`, which applies each rule to every run alike and makes no model calls.

## Possible bias
An AI assistant wrote both rules and had read some of the answers first, so treat v2 on the first case, and v3 throughout, as exploratory. The rolling summary's second-case answers came after both rules were fixed. Both rules help rival strategies, not this project's own memory design. A person has not checked either rule.
