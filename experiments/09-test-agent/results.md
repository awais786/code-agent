# Test agent on Sonnet, 2026-12-23

The worktree of PakistanX/ilmx-features-app#25, run through `openedx:test-run` from an Opus session. Posting and pushing
denied; the worktree and the running containers were the same before and after.

| Run | Cost | Time | Result |
|---|---|---|---|
| Full suite with CI's coverage gate | $0.22 (agent on Sonnet $0.06, Opus caller $0.16) | 146 s | 929 passed, 100% coverage |
| Lint (`uvx pre-commit`) | $0.17 (agent $0.03) | 16 s | 8 hooks passed, no files changed |

What went back to the Opus session: a 1,867-character summary in place of the suite's full output. The Opus session's
largest context in the run was 29k tokens; in the #9 build, where tests ran in the Opus session, the average was 117k.

Found and fixed:
- The first lint run could not start: `pre-commit` is not installed, and the agent rightly refused to install it (the #9
  build had installed it in a temporary environment). The ticket skill now checks tools first and passes
  `uvx pre-commit` when it is missing.
- Formatting hooks may rewrite files, which the agent's "change no files" rule did not allow for: it now may, and must
  name each file.
- Output piped through `tail` lost the exit code: the agent now sets `pipefail`.
