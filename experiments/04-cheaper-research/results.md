# Cheaper research, 2026-12-22

Ticket ilmx-features-app #18, planning only, same snapshot, prompt and settings as experiment 03. The main session runs on
Opus 5.5 in every run; only the research agent's model and instructions change. One run each; scored by Claude, not blind.

| | 03: agent on Opus | Lean, Opus | **Lean, Sonnet** | 03: no agent |
|---|---|---|---|---|
| Cost | $2.96 | $2.33 | **$1.41** (agent $0.42) | $1.70 |
| Time | 349 s | 294 s | **234 s** | 237 s |
| Agent lookups | 99 | 66 | **49** | none |
| Largest agent context | ~244k tokens | ~146k | **~71k** | none |
| Design | Filter marks, form errors (PR #19) | `pre_save` signal, holds the transaction during the call | **Filter marks, form errors (PR #19)** | Form only |
| Studio sign-up endpoint | Missed | Missed | **Covered** | Missed |
| Mark sent by the client dropped | No | n/a | **Yes** | n/a |
| Files changed | 0 | 0 | 0 | 0 |

"Lean" means: search first, read only the lines around a hit, stop once each report section has evidence, report under 900
words, at most 40 turns; and the main session re-checks only the three to five references the plan rests on.

Decision: the research agent uses Sonnet with the lean instructions. One ticket is not proof; rerun this comparison if a real
ticket shows a research miss.
