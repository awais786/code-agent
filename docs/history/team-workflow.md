# A better way to deliver Open edX tickets than the plain CLI

## Goal
- Turn a request into a PR a senior developer can trust and review quickly, the same way for everyone on the team.
- The agent is one part. The rest is shared: risk rules, project knowledge, and the proof every PR must carry.

## Spec: the workflow
1. **Define:** turn the request into requirements; list gaps and risks. It asks you if a gap changes the work.
2. **Design:** find the affected code, compare options, recommend one. High risk: you approve before any code.
3. **Build:** failing tests first, then the code, in a separate copy.
4. **Prove:** full tests, code review, and an attempt to break the change. At most 3 attempts at a failing check, then stop and report.
5. **Review:** a draft PR with proof for each requirement and what was not checked. You review and merge.
6. **Remember:** suggest a decision or lesson to keep. You accept or reject it.

## Spec: what is specific to Tutor and Open edX
- **Reads the installation:** Tutor version, plugins, mounts, release, and the platform commit the LMS container runs, which can differ from the local checkout.
- **Places the change:** Django plugin, filter, event, Tutor patch, MFE slot or theme before patching the platform, using the project's map in `CLAUDE.md`.
- **Tests the right copy:** a separate LMS or CMS container with the worktree mounted, because `tutor dev exec` tests the developer's checkout.
- **Remembers traps:** plugins that also load in Studio, filters dropped from "common" settings, Celery tasks that run in the request.
- **Leaves to people:** `tutor ... launch`, `stop`, `down`, `restart`, `do init`, `config save`, `images build`, and migrations on the site's database.

## Spec: risk levels
- **High:** login, permissions, payments, certificates or grades, learner data, database changes, platform or Tutor settings. Stops for design approval.
- **Low:** text, styling, small contained bugs. Goes straight to a draft PR. If unsure, treat it as high.

## What exists, what is missing
- **Written:** all six workflow steps with risk levels and draft PR with proof (`skills/ticket/SKILL.md`), the project map, and memory. No ticket has been through it yet.
- **Missing:** the guard against dangerous commands, a real run, and the comparison with the plain CLI.

## Plan
1. You and a teammate agree the risk list and what proof a PR must carry.
2. Correct the map and memory; add the three missing workflow parts. (Done 2026-12-21.)
3. Try two real tickets, one low and one high risk, with you watching and permission prompts on.
4. Do the same two tickets with the plain CLI in a separate copy. A teammate compares both PRs without knowing which is which.
5. If it is better: build the guard, then share it with the team. No unattended runs before the guard.
6. After that, each mistake becomes a test before the workflow is changed.

## What "better than the CLI" means
- Fewer missed requirements and fewer real problems found in review.
- Less of your time from request to merge-ready.
- Better on at least one of these and worse on neither, for both tickets. Otherwise keep only the map, risk list and PR proof.
- Two tickets show a big difference only. Usage cost is recorded, not yet known.

## Decisions for you
- Which low-risk ticket? Issue #13 in ilmx-features-app is proposed as the high-risk one.
- Is the high-risk list right?
- Use `openedx` or the existing `ilmx` plugin for ticket work? I recommend only one.
