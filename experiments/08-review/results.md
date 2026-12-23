# /openedx:review on PakistanX/ilmx-features-app#25, 2026-12-23

One run, main session on Opus, review worker on Sonnet, posting commands denied. $0.53 (worker $0.10), 104 s. Posted
nothing: the PR still had 0 reviews and 0 comments.

Verdict: ready after minor fixes. All 6 requirements met with tests named, all 4 approved decisions followed, no developer
replies yet. Five minor findings, including: the plan asked for a Studio check in the branch and the branch has none (the
six Studio checks were temporary); decision 1 says "PR and staff guide" but only the developer README has the note.

Wrong: the worker cited line numbers inside `diff.patch` rather than the source files (`course_defaults.py:80-106` in a
61-line file). The main session checked each claim, found they held, and rewrote the references. The agent now must cite
lines of the checkout named in `code.txt`.

## Cheaper helpers, 2026-12-23

`model:` in a skill's frontmatter runs that skill on the given model, even from an Opus session.

| Skill | Before | After | Quality |
|---|---|---|---|
| `index` check | Sonnet $0.12, 20 s | **Haiku $0.009**, 30 s | Same report: four extras, the `ilmx-adminpanel` name clash, correct `.gitignore` advice |
| `review` on #25 | Opus $0.53, 104 s | **Sonnet $0.32**, 64 s | Same verdict and the same two main findings, two new minor ones |

The Sonnet review again cited lines inside `diff.patch` (`course_defaults.py:116` in a 61-line file), and this time
nothing caught it, because the main session only checked blocker and major findings. The skill now checks every
`path:line` against the checkout, and the agent must Read a file before citing it.

## Plan review against built-in code review, 2026-12-23

Both on #25, in parallel, posting denied.

| | Plan review (`tutor-review-agent`) | Built-in `/code-review high` |
|---|---|---|
| Cost, time | $0.29, 70 s | $1.46, 397 s |
| Found | 4 minor gaps (no import test, Studio checks not in the branch, an untested fallback, a theoretical race) | 1 important: a rerun of a paid course gets a free `honor` mode, so learners earn certificates for free and miss the move to verified |

The plan review reported decision 1 ("staff delete `honor`") as followed, because the plan had agreed to it; the built-in
review judged what happens in real use. Decision (Awais): keep only the better one. `/openedx:review` now runs the built-in
review at `high`; `tutor-review-agent` and `review-run` were removed.
