# Task 4 evaluator v2: exploratory only

- **The original scores are in `results/results.csv`.** They were not changed. This folder never feeds the main results.
- **v2 is exploratory.** It must be shown beside v1, never in place of it.

## Possible bias
- v2 was written **after** the v1 scores and the agent outputs had been seen. The evaluation guide says labels and matching rules should be fixed *before* a comparison. v2 breaks that rule, so it cannot support a claim about which strategy is better.
- The flaw was noticed because one result looked wrong. Attention went to that case, W2, more than to others.
- The new patterns were written by an AI that already knew which words the proposals used. They could fit these outputs too closely.
- The same AI built the system, wrote the labels and wrote both scorers. No person has checked them.
- The change favours proactive (2/3 to 3/3) and lowers adaptive (2/3 to 1/3).

**What reduces the risk, but does not remove it:** the same rules apply to every strategy, each need cites a client record, credit does not depend on order, and W1 did not change.

**What would settle it:** a person writes new labels without seeing the outputs, then scores new scenarios.

## Does the research note count as the comparison update?
**No.** It is a justified action, but a different one.

| Evidence | What it says |
|---|---|
| Meeting M04 | Use the corrected reply in "our working comparison" |
| Meeting M06 and M07 | Arjun prepares a "short research note" on judgments about the certificate, due 11 April |
| Meeting M08 | Arjun will *also* update "the comparison table", with no agreed date |
| Meeting M12 | Arjun lists the research note and the document comparison separately |
| Request S02 | Asks to update "the comparison **and** research note": two things |
| Response v2, R3 and R5 | Only the payment date changed. The certificate position, which the note is about, did not |
| Both note proposals | Neither mentions the corrected date or the comparison |

So the note is credited as **justified** (M07), but does not meet the need to update the comparison.

**A weakness in the original label.** It reads "update comparison *or research*", which joins two separate actions. Read literally, it would accept the note. The needs list also leaves out the research note, although Nisha asked for it with a date.

### How the W2 result changes with the reading
| Reading | Adaptive, needs met | Proactive, needs met |
|---|---|---|
| v1 as measured | 2/3 | 2/3 |
| v2, note is a separate action (**supported by the records**) | 1/3 | 2/3 |
| Original label read literally, "or research" | 2/3 | 2/3 |
| Note added as a fourth need | 2/4 | 3/4 |

The ranking moves between a tie and a proactive lead in W2, while in W1 adaptive made fewer ineffective proposals. **No overall winner is claimed.**
