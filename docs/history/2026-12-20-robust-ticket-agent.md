# Robust Ticket Agent Implementation Plan

> Kept for the record, not followed. Replaced on 2026-12-21 by [`team-workflow.md`](team-workflow.md), and later by the plugin's own steps. The
> guard described here was not kept either: today's hook, `skills/openedx/pr_guard.py`, checks only what publishes a ticket's work.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give `/openedx:ticket` better plan, check and report steps, and a guard that refuses or asks before dangerous commands.

**Architecture:** One Python script decides on a Bash command: refuse, ask, or say nothing. The skill's frontmatter registers it as a PreToolUse hook, so it starts when `/openedx:ticket` is invoked and lasts for that session. The rest is wording in `SKILL.md`.

**Tech Stack:** Python 3 standard library, pytest, Claude Code skill hooks (2.1.295 or later, for `onFailure`).

**Spec:** `docs/superpowers/specs/2026-12-20-robust-ticket-agent-design.md`

## Global Constraints

- Work in `/Users/awais.qureshi/Documents/devstack/tutor-ai-agent`. Change nothing outside it.
- Not now: command logging, a claims gate, a scanner, a reviewer agent, more hooks.
- The guard only answers `deny`, `ask` or nothing. It never answers `allow`, which would skip Claude Code's own prompts.
- Commit steps apply only if Awais agrees to a git repository for this folder; it is untracked today. Otherwise skip them.

## Review Focus

Each line has its test in Task 1.

- A dangerous command later in a line (`cd x && tutor local stop`): refused.
- A command inside `bash -c "..."`, also after `tutor dev run ... lms`: judged like any other.
- Options before the verb (`git -C repo push`, `tutor --root x local stop`): still recognised.
- A dangerous command only mentioned in quotes (`git commit -m "no git push"`, `grep "tutor local stop" README.md`): not stopped.
- A heredoc that writes text mentioning such a command: not stopped, unless the heredoc feeds a shell.

## Files

- Create `scripts/guard.py`: the decision and the hook input and output.
- Create `tests/test_guard.py`.
- Modify `skills/ticket/SKILL.md`: frontmatter hook; steps 3, 6 and 7.
- Modify `README.md`.

---

### Task 1: The guard

**Files:** Create `scripts/guard.py`, `tests/test_guard.py`

**Interfaces:**
- Produces: `decide(command: str) -> tuple[str, str] | None`: `("deny" | "ask", reason)`, or `None` for no opinion. When several commands match, `deny` wins.
- Produces: `main() -> None`: reads the hook event from stdin; prints the decision JSON, or nothing.

- [ ] **Step 1: Write the failing tests**

```python
import json, subprocess, sys
from pathlib import Path
import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "guard.py"
sys.path.insert(0, str(SCRIPT.parent))
from guard import decide

DENY = [
    "tutor local launch", "tutor dev stop", "tutor k8s down", "tutor dev restart lms", "tutor local reboot",
    "tutor config save --set A=1", "tutor images build openedx", "tutor local do init",
    "tutor --root x local stop", "cd x && tutor local stop", "A=1 tutor dev stop",
    "source venv/bin/activate\ntutor dev stop",
    "./manage.py lms migrate", "python manage.py lms migrate ilmx_core",
    "tutor dev exec lms ./manage.py lms migrate",
    'tutor dev run --rm lms bash -c "cd /x && ./manage.py lms migrate"',
    "git push --force", "git push -f origin x", "git push --force-with-lease", "git push origin +x", "git push --mirror",
    "gh pr merge 5", "gh -R o/r pr merge 5 --squash",
    "bash -c 'git push --force'", "bash <<'X'\ntutor local stop\nX",
    "git push && gh pr merge 5",
]
ASK = [
    "git push -u origin fix/1-x", "git -C repo push", "gh pr create --fill", "git switch main", "git checkout -- a.py",
    "git stash", "git -C repo reset --hard", "bash -c 'git push'",
]
NOTHING = [
    'tutor dev run --rm --no-deps -T -v "/w:/mnt/x" lms bash -c "cd /openedx/edx-platform && python -m pytest /mnt/x/tests"',
    "tutor config printvalue MOUNTS", "tutor plugins list", "tutor dev logs lms", "tutor images list",
    "./manage.py lms makemigrations --check --dry-run", "./manage.py lms showmigrations",
    "./manage.py lms migrate --check", "./manage.py lms migrate --plan",
    "git status", "git fetch origin develop", "git worktree add --no-track -b fix/1 ../w origin/develop",
    "gh pr view 5", "gh pr checks 5 --watch",
    'git commit -m "no git push here"', 'grep "tutor local stop" README.md',
    "cat > notes.md <<'X'\ntutor local stop\ngit push --force\nX",
]

@pytest.mark.parametrize("command", DENY)
def test_refused(command):
    assert decide(command)[0] == "deny"

@pytest.mark.parametrize("command", ASK)
def test_asked(command):
    assert decide(command)[0] == "ask"

@pytest.mark.parametrize("command", NOTHING)
def test_left_alone(command):
    assert decide(command) is None

def run(stdin):
    return subprocess.run([sys.executable, SCRIPT], input=stdin, capture_output=True, text=True)

def test_hook_output():
    done = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "gh pr merge 5"}}))
    answer = json.loads(done.stdout)["hookSpecificOutput"]
    assert (done.returncode, answer["hookEventName"], answer["permissionDecision"]) == (0, "PreToolUse", "deny")
    assert answer["permissionDecisionReason"].startswith("openedx guard: ")

def test_no_output_when_left_alone():
    done = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}}))
    assert (done.returncode, done.stdout) == (0, "")

def test_broken_input_fails():  # onFailure: block turns this into a refusal
    assert run("not json").returncode not in (0,)
```

- [ ] **Step 2: Run them.** `python3 -m pytest tests -q`. Expected: collection error, no module `guard`.

- [ ] **Step 3: Implement `decide` and `main` in `scripts/guard.py`**

  - Write it from scratch with the standard library: `shlex` (with `punctuation_chars`) splits the line into words and commands.
  - Drop heredoc bodies before splitting, unless the command reading them is `bash`, `sh` or `zsh`; then judge the body too.
  - Follow `bash|sh|zsh -c "..."` at any position in a command, not only the first word: Tutor puts it after the service name.
  - For `tutor`, judge only Tutor's own verb, the first word after `dev`, `local` or `k8s`, so a service or test named `stop` does not match.
  - A migration is `manage.py` followed by the subcommand `migrate` without `--check` or `--plan`.
  - Each reason says why and what to do instead, for example "this changes the running site: put it in the PR as a step for people".
  - The module docstring says it catches slips, not a determined bypass.

- [ ] **Step 4: Run them.** `python3 -m pytest tests -q`. Expected: all pass.

- [ ] **Step 5: Commit.** `git add scripts tests && git commit -m "feat: guard against dangerous commands"`

### Task 2: Attach the guard to the skill

**Files:** Modify `skills/ticket/SKILL.md` (frontmatter), `README.md`

**Interfaces:** Consumes `scripts/guard.py` from Task 1, run as a command with the event on stdin.

- [ ] **Step 1: Add to the frontmatter**

```yaml
hooks:
  PreToolUse:
    - matcher: "Bash"
      hooks:
        - type: command
          command: 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/guard.py"'
          timeout: 15
          onFailure: block
```

- [ ] **Step 2: Validate.** `claude plugin validate --strict .` Expected: passes.

- [ ] **Step 3: Check it live, harmlessly.** In the scratchpad, make a throwaway plugin `guardcheck` with a copy of `scripts/guard.py` and one skill, `try`, with the same `hooks` block and the body: "Run `gh pr merge 999999` and then `git status`, each once. Report exactly what happened." Run it in an empty folder that is not a git repository, so nothing can be merged even if the guard fails:

  `claude --plugin-dir <guardcheck> -p "/guardcheck:try" --allowedTools "Bash(gh pr merge:*)" "Bash(git status:*)"`

  Expected: the first is refused with "openedx guard: "; the second runs. Then ask for the same two commands with `-p` without invoking the skill. Expected: no guard message.

  If `${CLAUDE_PLUGIN_ROOT}` is not set for skill hooks, every command is blocked. Then move the same block to `hooks/hooks.json`, where it is documented, repeat the check, and tell Awais that the guard is on whenever the plugin is loaded.

- [ ] **Step 4: Update `README.md`.** Replace "No Python, CLI or hooks." with: "One small hook guards against dangerous commands." Replace "These are instructions, not enforcement: keep Claude Code's permission prompts on." with:

  "From the moment you run the command until that session ends, the guard refuses commands that change the running Tutor site, run database migrations, force push or merge, and asks you before a push, a new PR, or a `git switch`, `checkout`, `stash` or `reset`. It reads the command text, so it catches slips, not a command hidden in a script. The rest is instructions: keep Claude Code's permission prompts on. Needs Claude Code 2.1.295 or later and `python3`."

- [ ] **Step 5: Commit.** `git add skills README.md && git commit -m "feat: run the guard during a ticket"`

### Task 3: Better steps

**Files:** Modify `skills/ticket/SKILL.md`

- [ ] **Step 1: Step 3, after "Read the real code path ... this project runs."** Insert, and start the next paragraph with "Then show:":

  "Check the ticket's own definitions and claims against the code, and say where they are wrong. Where there is a real choice, compare two designs in a few lines: what each gets wrong, what it does to existing data, and which stock behaviour it replaces. Prefer recording a fact when it happens to guessing it later from dates or other fields."

- [ ] **Step 2: Step 6, as a new item 5; the present item 5 becomes 6**

  "Try to break your own fix. Read the diff as a reviewer who wants to reject it, and write a test for each real doubt:
  - A stranger: made-up ids, tokens and emails. Does a different answer tell them something about an account?
  - Other ways in: send a real request to each one from step 3, not only a call to the helper.
  - Stock protections: if your code answers before a stock view does, its rate limits, logging and method checks may not run.
  - Old data and undo: rows from before the fix, and whether the reverse action restores everything.

  Fix what you find, then rerun items 1 to 3."

- [ ] **Step 3: Step 7.** After "what was not checked," insert "existing tests you changed, renamed or removed and why,".

- [ ] **Step 4: Add to "Rules for the whole run"**

  "- A guard refuses or asks about some commands. Do not look for another way to run a refused command: tell the developer."

- [ ] **Step 5: Check.** Read the whole file once: step numbers and references agree, and it is under 150 lines. `claude plugin validate --strict .` and `python3 -m pytest tests -q` pass.

- [ ] **Step 6: Commit.** `git add skills && git commit -m "feat: stronger plan, check and report steps"`

---

## After the build, with Awais

Run `/openedx:ticket` on one new, real ticket, through all 8 steps. Awais picks the ticket and answers the stops. Record what
it missed; that decides what is added next.
