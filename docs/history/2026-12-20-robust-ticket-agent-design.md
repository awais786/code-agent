# More robust `/openedx:ticket`: design

> Kept for the record, not followed. Replaced on 2026-12-21 by [`team-workflow.md`](team-workflow.md), and later by the plugin's own steps. The
> guard described here was not kept either: today's hook, `skills/openedx/pr_guard.py`, checks only what publishes a ticket's work.

Status: approved by Awais, 2026-12-20.

## Why

Better fixes and fewer dangerous slips, while keeping the plugin small.
Hooks and skills are added when needed, not by default.

## When something is added

- **A step in `SKILL.md`:** the agent has to judge something.
- **A hook:** one slip does harm that is hard to undo, and the command itself shows it.
- **A skill or agent:** a real run shows a miss that a step did not fix, or people need that part on its own.

## Changes

1. **Better steps in `skills/ticket/SKILL.md`**, from the mistakes found on issue #17 and in the gate work after it:
   - Step 3: check the ticket's own claims against the code; compare two designs when there is a real choice; record a
     fact when it happens instead of guessing it later.
   - Step 6: try to break the fix: what a stranger can learn or do, missed ways in, stock protections that no longer run
     (rate limits, logging), old data and undo.
   - Step 7: list existing tests that were changed, and why.
2. **One guard hook** on Bash commands, a small Python script with tests:
   - Refuse: `tutor` launch, stop, down, restart, `config save`, `images build`, `do init`; database migrations (checks such
     as `makemigrations --check` stay allowed); force push; `gh pr merge`.
   - Ask the developer: `git push`, `gh pr create`; `git switch`, `checkout`, `stash` and `reset`, which can disturb the
     developer's own checkout.
   - Everything else runs as it does today.
3. **README:** it now says "No Python, CLI or hooks"; describe the guard and its limits.

## Not now

Command logging, a claims gate, a scanner, or a separate reviewer agent. The reviewer is the first candidate if a real run
misses something that the built-in `code-review` should have caught.

## Approaches

- A. Better steps only: smallest, but nothing stops a dangerous command.
- B. A plus a separate reviewer: catches more, costs more per ticket, overlaps with `code-review`.
- C. Split into plan and ticket commands: tidier, no sign of better fixes.
- **Chosen direction: A, with hooks and skills when needed** (Awais, 2026-12-20). Starting with the one hook is Claude's proposal.

## Limits

The guard reads command text. It catches slips, not a determined bypass such as a command hidden in a script. Claude Code's
permission prompts stay on.

## How we know it worked

- Guard tests pass: each refused, asked and allowed command above, including `tutor dev run` and `tutor config printvalue`.
- One new, real ticket goes through all 8 steps. Record what it missed; that decides what is added next.

## Left to the builder

Whether the hook can be limited to a ticket run, or is on whenever the plugin is loaded. Check this first; limited is better.
