# Release check for 0.2.0, 2026-12-23

Installed from GitHub into an empty Claude Code config (`claude plugin marketplace add`, then `install`). The installed
copy was identical to `main`. Each command then ran from that copy, posting and pushing denied.

| Command | Model | Cost, time | Result |
|---|---|---|---|
| `/openedx:index` | Haiku | $0.01, 20 s | Ready and synced, 527 files; extras and the `ilmx-adminpanel` name clash reported; nothing changed |
| `/openedx:research` (enrollment mode of an honor-only course) | Sonnet | $0.13, 39 s | Correct path with `path:line`: `CourseEnrollment.enroll`, `_default_course_mode`, ilmX's receivers |
| `/openedx:review` PakistanX/ilmx-features-app#25 | Opus (built-in review) | $1.46, 339 s | 3 findings, one new and real (a failed rerun's record can take the mode from a new course with the same key); nothing posted |
| `/openedx:e2e` (two runs earlier today) | Sonnet | $0.33, 136 s | 7 checks passed, nothing left |
| `test-run` (earlier today) | Sonnet | $0.06 of agent time | 929 passed, 100% coverage |

Static checks: `claude plugin validate` passes (only warning: no icon); every skill and agent's frontmatter parses; no
skill names a missing one; no broken links; the e2e scripts compile.

Found: the version was still 0.1.0, so earlier installs would not update. Now 0.2.0, with update steps in the README.
Not run here: a whole `/openedx:ticket`, which the developer runs on the next real ticket.
