# Task 1 scores with short month names accepted

**The original scores (v1) in `results/results.csv` are unchanged.** Show v2 beside them, never in place of them.

- **What was wrong:** the scorer looks for "28 march" and "29 march". The single agent wrote "28 Mar 2026" and "29 Mar 2026", so two correct dates counted as missing.
- **The change:** short month names are written in full, in every run alike. Then the original scoring function runs. Nothing else is different.
- **Effect:** the single agent's complex brief goes from 3 of 6 to 5 of 6, the same as the three multi-agent designs. No other score changes.
- **What all four designs missed:** any of the three expected judgments on no-dues certificates.

`scores.csv` lists both versions, the points still missing, and a fingerprint of each raw file. It comes from `python experiments/rescore_t1_dates.py`, which makes no model calls.

## Cost, without the lost drafts
A harness fault cut the final draft of three complex runs short, and those drafts were requested again. `useful_calls` and `useful_tokens` leave the lost drafts out. On the complex brief the single agent used 3 calls and 3,701 tokens; the others used 4 or 5 calls and 7,917 to 8,604 tokens. The single agent's last call is estimated, because Groq reported no count for it.

## What the score does not show
The single agent never searched the judgments. It cited a case that does not exist: "M/s. XYZ v. ABC, 2015 (2) SCC 123". The other designs searched, found nothing that applied and said so.

## Possible bias
The date rule was written for Task 2 at 07:50 on 28 December 2026, before this single-agent run existed. The decision to use it here was made at 08:27 by an AI assistant who had just read the run. A person has not checked it.
