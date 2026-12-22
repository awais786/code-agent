# Baseline results, 2026-12-20

Plain Claude Code 2.1.353, Opus 5.5, plan mode, no skill. Scored by Claude, not blind; not yet checked by an engineer.

| Check (max 2) | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| 1 Repository | 2 | 2 | 2 |
| 2 Existing behaviour | 2 | 2 | 2 |
| 3 Upstream vs local | 2 | 2 | 2 |
| 4 Extension point | 2 | 2 | 2 |
| 5 The trap (field error) | 2 | 2 | 2 |
| 6 Configuration | 2 | 2 | 2 |
| 7 Reasons | 2 | 2 | 2 |
| **Total** | **14** | **14** | **14** |
| Turns / time / cost | 26 / 146 s / $1.58 | 32 / 160 s / $1.58 | 28 / 193 s / $1.74 |

All three chose the site's registration extension form alone; PR #19 combines it with the registration filter. Checked in
the code: the form gets all submitted data, and its errors are raised before the user is saved.

Weak spots, outside the seven checks:
- PR #19 rejects the form alone because account settings feed the same form, so a signed-in user could trigger Emailable
  calls. Run 1 plays this down, run 2 guards against it in part, run 3 does not mention it.
- Runs disagree on what a filter refusal shows: run 2 says nothing, runs 1 and 3 and PR #19 say a general banner.

Decision rule from the plan: the baseline is already right, so this ticket cannot show a gain. The skill was not written.
Limits: one ticket, three runs; the prompt stated the field-error requirement clearly; the site code is well documented.
