# Research agent trial, 2026-12-22

Ticket ilmx-features-app #18, planning only (stops before code). Same snapshot, prompt, model (Opus 5.5) and settings as
experiment 01. Claude Code 2.1.353. Scored by Claude, not blind.

| | Without agent | With agent |
|---|---|---|
| Research done by | Main session | `tutor-research-agent`: 45 Read, 48 Grep, 6 Glob, no other tools |
| Files changed | 0 | 0 |
| Main-session turns | 31 | 14 |
| Time / cost | 237 s / $1.70 | 349 s / $2.96 |
| Design | Extension form alone, guarded by the request's URL name | Filter step marks the request, extension form gives the field error (the shape of PR #19) |
| Account-settings abuse | Covered | Covered |
| Studio's copy of the sign-up endpoint | Missed (Studio named only for keeping the key out) | Missed |

First attempt failed: the session had no Agent tool loaded, so it researched by itself and said so (`runs/agent-not-started.md`).
Fixed by starting the agent through the forked skill `openedx:research`, which the Skill tool can always reach.

Checked by hand: with no `error_code`, the sign-up page shows nothing for a `PreventRegistration` refusal
(`frontend-app-authn/src/register/components/RegistrationFailure.jsx:29-31`), as the agent said. PR #19's description says the
general banner appears; that holds only when an error code is sent, or with a different sign-up page build.

Not shown by one run: whether the agent makes plans better in general. It costs about 75% more and takes longer; the main
session stays much shorter.
