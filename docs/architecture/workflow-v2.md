# Open edX Agentic Engineering Workflow — Specification v2.1

**Product:** `openedx-claude-plugin`  
**Date:** December 2026 (decisions applied 2026-12-23)  
**Status:** the first release (section 15) is built; the rest is proposed. v2.1: the decisions in section 0 apply and override anything below that differs  
**Runtime:** Claude Code native

> The plugin is now called `code`, and `/openedx:ticket` is `/code:openedx`. This specification covers only that workflow. Since it was
> written, publishing has an extra gate: decision 5 no longer holds, see [Safety](../../README.md#safety).
> Where this page says `task.yaml` and `verification.yaml`, the files are `task.json` and `verification.json`, and `skills/ticket/` is
> `skills/openedx/`. [Existing] and [Proposed] describe plugin 0.4.0, not today.

## 0. Decisions (2026-12-23)

Labels used in this document: **[Existing]** works in plugin 0.4.0 today; **[Proposed]** is new work; **[Deferred]**
waits for a measurement.

1. **Four risk levels** (section 8.1). High needs the reporter's answer on the ticket, then the developer's approval in
   the session. Critical stops before the critical operation.
2. **First release is the MVP only** (section 15): state, a saved plan, approvals, a requirement-to-proof table and
   resume, tried on one real ticket, then a second.
3. **Check results** decide whether a PR is allowed (section 10.2). A missing result is never a pass.
4. **Evaluation compares against the current plugin** on five tickets, with extra cost under about 25% (section 13).
5. **Approval** on high risk is a ticket comment, then the session ([Existing] since 0.4.0). Pushing and the draft PR rely
   on Claude Code's permission prompts, with no extra gate ([Existing]).
6. **Review** stays the built-in `/code-review`, plus the plugin's guidelines ([Existing]).
7. **Knowledge** keeps the existing `memory/` layout. The folders in section 9.1 are examples, not a migration.
8. **Planning stays in the main session**, saved as Markdown. No planning agent.
9. **No plan-review agent yet** [Deferred]: one measured experiment decides.
10. **Data files only where a script reads them:** `task.yaml` and `verification.yaml`, checked by one small script.
    Agent reports stay Markdown.
11. **Safety invariant:** the workflow never changes the running site. It reads Tutor settings to tell development,
    staging and production apart before it proposes or runs any operation.
12. **Cost is recorded per ticket; there is no code index:** `task.json` keeps the cost of each step (main session and each
    agent, tokens and an estimated dollar figure). The codegraph index was removed in 0.8.0: in
    [experiment 11](../../experiments/11-research-cost/README.md) it made research no cheaper and no clearly better.

## 1. Executive summary

Evolve `openedx-claude-plugin` into a reliable, context-aware engineering workflow that takes an Open edX issue from initial understanding through implementation, independent review, verification, and draft pull request.

The objective is not to build another autonomous coding agent. It is to improve how existing Claude Code capabilities work together.

The system should:
- Understand the issue and the actual Open edX installation.
- Decide what investigation and engineering work is required.
- Delegate focused work to specialist agents.
- Preserve context and decisions between workflow stages.
- Require human decisions at meaningful risk boundaries.
- Verify changes against explicit requirements.
- Learn validated engineering lessons from completed work.
- Measure whether the workflow produces better results than ordinary Claude Code.

### Product principles

1. Reliability over autonomy.
2. Evidence over assumptions.
3. Project-specific knowledge over generic Open edX knowledge.
4. Small, focused agent responsibilities.
5. Human approval for consequential decisions.
6. Verification before claiming completion.
7. Reproducible workflows rather than conversational guesswork.
8. Use Claude Code capabilities before introducing custom infrastructure.

## 2. Existing system and scope

The current repository provides the foundation:

| Existing component | Responsibility |
|---|---|
| `/openedx:ticket` | Ticket-to-draft-PR workflow |
| Project Intelligence | Maps installation and repositories |
| Research | Read-only code investigation |
| Test Run | Runs tests and lint in a separate context |
| Review | Independent code review |
| E2E | Tests against temporary LMS and Studio |
| Knowledge | Reads and proposes reusable lessons |
| Dashboard | Local session and agent monitoring |

Retain the existing workflow and components where they work. Improve their contracts and coordination rather than replacing them.

### In scope

- Workflow orchestration improvements.
- Conditional workflow routing.
- Structured specialist handoffs.
- Context and state management.
- Improved approval gates.
- Independent plan and implementation review.
- Requirement-to-verification traceability.
- Engineering memory improvements.
- Workflow evaluation and observability.

### Out of scope

- New custom agent runtime.
- Replacing Claude Code.
- LangGraph or another orchestration framework.
- A mandatory Python backend.
- A cloud-hosted multi-agent platform.
- Autonomous production deployment or merging.
- A code index or a code graph (decision 12).

## 3. Target architecture

The architecture has four logical layers:

1. **Engineering interface:** Claude Code commands and skills such as `/openedx:ticket`, `/openedx:research`, `/openedx:review`, and `/openedx:e2e`.
2. **Workflow orchestration:** Ticket lifecycle, routing, checkpoints, approvals, and recovery.
3. **Engineering specialists:** Research, planning, implementation, review, and verification.
4. **Engineering intelligence:** Project Intelligence, knowledge, task evidence, and evaluation.

### Runtime

Claude Code remains responsible for:
- Agent execution and context isolation.
- Tool permissions.
- File operations and code editing.
- Skills and subagents.
- MCP integration.
- User permission prompts.

The plugin defines the engineering process and responsibilities of each specialist.

There should be no parallel agent execution unless tasks are genuinely independent and their outputs can be safely reconciled.

## 4. Core workflow

The central entry point remains:

```text
/openedx:ticket <issue-url>
```

The orchestrator controls this lifecycle:

1. **Understand:** Fetch issue, comments, existing PRs and branches. Define acceptance criteria and identify ambiguity.
2. **Load Project Intelligence:** Identify release, Tutor configuration, repositories, forks, plugins, mounts, dependencies and relevant engineering knowledge.
3. **Investigate:** Delegate read-only research. Trace the actual code path, identify root cause and examine alternative entry points.
4. **Plan:** Produce an evidence-backed technical plan, affected repositories, implementation approach, tests and rollout implications.
5. **Risk and approval:** Classify the change and stop for human decisions when required.
6. **Prepare workspace:** Create an isolated worktree and record the base commit and branch.
7. **Implement:** Write regression tests first, implement the smallest change and preserve project conventions.
8. **Verify:** Run targeted tests, complete test suites where appropriate, lint, migrations, review and E2E.
9. **Prepare pull request:** Produce a draft PR with requirements, implementation decisions, verification evidence and outstanding risks.
10. **Capture knowledge:** Propose reusable engineering lessons. Save only after human approval.

### Conditional execution

The orchestrator must not blindly execute every stage.

| Ticket type | Workflow |
|---|---|
| Small isolated bug | Research → Plan → Build → Verify → PR |
| Complex bug | Research → Plan → Build → Review → E2E → PR |
| Authentication/security | Threat analysis → Human approval → Build → Independent review → Verify |
| Database change | Impact analysis → Migration plan approval → Build → Migration verification |
| Tutor upgrade | Compatibility analysis → Dependency impact → Migration planning → Build and test |
| Incomplete requirements | Research → Clarification → Pause → Resume |
| Existing implementation | Investigate existing PR/branch → Report → Stop or continue with approval |

The workflow must support skipping irrelevant stages while recording why they were skipped.

## 5. Workflow orchestration specification

### 5.1 Orchestrator responsibilities

The Ticket Orchestrator is responsible for:

1. Maintaining the overall ticket lifecycle.
2. Determining the next eligible stage.
3. Selecting the appropriate specialist.
4. Preparing the specialist's context.
5. Validating returned results.
6. Recording decisions and evidence.
7. Detecting failures and uncertainty.
8. Applying risk-based approval rules.
9. Resuming interrupted workflows.
10. Producing the final engineering report.

The orchestrator should not perform every specialist's work itself.

### 5.2 Workflow states

| State | Meaning |
|---|---|
| `NEW` | Ticket received |
| `UNDERSTANDING` | Requirements being established |
| `PROJECT_ANALYSIS` | Project context being loaded |
| `RESEARCHING` | Code investigation underway |
| `PLANNING` | Technical plan being prepared |
| `AWAITING_APPROVAL` | Human decision required |
| `READY_TO_BUILD` | Plan approved |
| `IMPLEMENTING` | Code changes underway |
| `VERIFYING` | Tests and verification underway |
| `REVIEWING` | Independent review underway |
| `PR_READY` | Draft PR can be prepared |
| `COMPLETED` | Workflow finished |
| `BLOCKED` | External dependency or unresolved issue |
| `FAILED` | Unrecoverable workflow failure |
| `CANCELLED` | User cancelled the workflow |

Transitions must be explicit. `RISK_ASSESSMENT` is a decision stage, not necessarily a separately persisted state.

Example:

```text
RESEARCHING
    |
    v
PLANNING
    |
    v
RISK_ASSESSMENT
    |
    +---- Low risk ------> READY_TO_BUILD
    |
    +---- High risk -----> AWAITING_APPROVAL
                                |
                                v
                           READY_TO_BUILD
```

### 5.3 Transition rules

- Only the orchestrator may advance the lifecycle.
- Specialists return results; they cannot independently mark a ticket complete.
- A failed stage cannot be silently treated as successful.
- Approval must be attached to the specific plan or decision it approves.
- Changes to an approved plan may invalidate its approval.
- A completed stage should not be rerun without a reason.
- Resumption must verify that the worktree and repository state still match the saved task.
- Every state transition must record its reason.

### 5.4 Stage execution contract

Each stage follows the same execution pattern:

```text
1. Check prerequisites.
2. Prepare stage input.
3. Execute specialist or workflow.
4. Validate output.
5. Record artifacts and evidence.
6. Evaluate success or failure.
7. Update task state.
8. Determine next stage.
```

If validation fails, the orchestrator should retry with a specific correction request or stop with a useful explanation. Do not introduce unlimited retries.

## 6. Specialist specifications

The objective is not to create a large multi-agent team. Keep specialists small and focused.

### 6.1 Research Specialist

**Status:** Existing capability; improve its contract.

**Responsibility:** Investigate an Open edX issue without modifying code.

Inputs:
- Ticket and acceptance criteria.
- Open edX release.
- Repository locations and base branches.
- Tutor configuration and mounts.
- Relevant Project Intelligence.

Outputs:
- Actual execution path.
- Root cause or current behavior.
- Stock versus local code.
- Relevant extension points.
- Other entry points.
- Existing tests.
- Proposed change location.
- Unverified assumptions.

Constraints:
- Read-only tools.
- No shell execution.
- No code modification.
- No external posting.
- Evidence required for code claims.

Keep the existing `tutor-research-agent`; improve output validation rather than replacing it.

### 6.2 Planning (main session)

**Status:** [Existing] in step 3 of `/openedx:ticket`; [Proposed] save it as `plan.md` with a version number.

Planning stays in the main session, not in a separate agent: the main session holds the ticket, the project facts and the
conversation, and on real tickets that context produced the key decisions (the PKR currency on #9, the no-fork rule on #10).

`plan.md` holds:
- Requirements, numbered (`REQ-01`...), each provable by a test or a check.
- Cause or current behaviour, with `path:line`.
- The chosen approach and the one rejected, and why.
- Repositories and files.
- Tests per requirement, and which checks apply (section 10).
- Risk level with the reason, rollout, open questions and assumptions.
- `Plan version: N`. Any material change raises N and voids an earlier approval (section 8.3).

No code is written while planning.

### 6.3 Plan review

**Status:** [Deferred].

Not built in v2.1. On ilmx-features-app#25 a reviewer that checked the work against its plan missed a bug the plan had
approved; the built-in review found it. Run one measured experiment first: a reviewer that challenges the plan itself
(missing cases, wrong repository, other ways in) on the evaluation tickets of section 13, compared with no plan review.
Adopt it only if it catches what the later review misses, within the cost target.

### 6.4 Implementation Specialist

**Status:** Existing capability; improve execution discipline.

**Responsibility:** Implement the approved plan.

Responsibilities:
1. Write tests first.
2. Confirm tests fail for the expected behavioral reason.
3. Implement the smallest appropriate change.
4. Run focused tests.
5. Update task evidence.
6. Report deviations from the plan.

Constraints:
- Work only in the assigned worktree.
- No production environment modifications.
- No unapproved dependency or architecture changes.
- No merging or deployment.
- Escalate when the approved plan becomes invalid.

Implementation remains in the main Claude Code session initially. Do not introduce another autonomous coding agent in v2.

### 6.5 Review Specialist

**Status:** Existing capability; strengthen independence.

**Responsibility:** Identify defects that implementation and tests might have missed.

Review against:
- Actual ticket requirements.
- The code diff.
- Security implications.
- Existing platform behavior.
- Regression risks.
- Open edX conventions.
- Unintended behavior and backward compatibility.

The reviewer must not simply validate the implementation against its own plan. It should independently challenge the actual change.

Use Claude Code's built-in code review, supplemented by plugin guidelines and evidence checks. [Existing] in 0.4.0; on #25 it found a defect the approved plan contained, which is the independence this section asks for.

### 6.6 Verification Specialist

**Status:** Existing capability; improve reporting.

**Responsibility:** Establish whether implemented behavior actually works.

| Level | Verification |
|---|---|
| 1 | Targeted unit tests |
| 2 | Integration tests |
| 3 | Lint and static checks |
| 4 | Migration validation |
| 5 | LMS/Studio E2E |
| 6 | Regression and security checks |

Keep the current `tutor-test-agent` and E2E workflow.

The verification specialist must not modify application code. It reports failures to the orchestrator, which routes them back to implementation.

## 7. Handoffs and state files

**Status:** reports [Existing]; state files [Proposed].

Agents keep returning their fixed Markdown reports (the research agent's sections, the test agent's summary and
failures). A machine-readable envelope on every reply is not added: nothing would read it, it costs tokens, and it can
come back malformed.

Only two files are data, because a script reads them:

- `task.yaml`: the workflow state, the stages done or skipped with reasons, the plan version, the approvals, the worktree
  path, branch and base commit, and the PR link.
- `verification.yaml`: each requirement and check with its result (section 10.2) and the evidence.

One small script (`skills/ticket/check_task.py`, standard library only) checks both: required fields, allowed values,
that every requirement has a result, that an approval matches the current plan version, and whether a PR is allowed.
The orchestrator runs it before each state change and before step 7.

Rules that stay: every finding separates evidence from assumptions; file references use repository paths and line numbers;
missing evidence is reported, never filled in; a failed or incomplete result cannot advance a stage that depends on it.

## 8. Human approval and safety model

Human approval must be based on risk and consequences, not merely the number of workflow steps.

### 8.1 Risk classification

**Status:** [Proposed]; today the plugin has two levels.

| Risk | Examples | Behaviour |
|---|---|---|
| Low | Documentation, tests, isolated fixes | Proceed |
| Medium | Normal application changes | Proceed with normal verification |
| High | Authentication, permissions, certificates, learner data, migration code | The reporter's answer on the ticket, then explicit approval in the Claude Code session |
| Critical | Destructive or irreversible production operations | Stop. No automated execution of the operation |

- Changing migration code is high. Running a migration against production data is critical.
- Critical does not stop investigation or a written proposal: only the critical operation itself.
- Builder's call, to confirm: payments, grades, and platform or Tutor settings stay high, as in the current plugin. When
  unsure between two levels, take the higher.

### 8.2 Approval checkpoints

Require approval for:
- High-risk plans, in two parts: a comment on the ticket that tags the reporter, with findings, numbered questions and
  recommendations ([Existing] since 0.4.0, posted only after the developer's yes), then the developer's approval in the
  session after the reporter answers.
- A material change to an approved plan.
- Posting any comment on GitHub.
- Saving shared engineering knowledge.

Pushing the branch and creating the draft PR use Claude Code's own permission prompts; there is no extra workflow gate.
Destructive or irreversible operations are critical and are not run (section 8.1).

### 8.3 Approval record

Kept in `task.yaml`:

```yaml
approvals:
  - type: plan
    plan_version: 2
    reporter_answer: "https://github.com/<org>/<repo>/issues/10#issuecomment-..."
    session_approval: approved
    at: "2026-12-23T12:00:00Z"
```

If the plan version changes, the approval no longer applies and the checker refuses the next stage.

### 8.4 Non-negotiable safety rules

- Never change the running site, in any environment. Read Tutor settings (`tutor config printvalue`, rendered settings) to tell development, staging and production apart before proposing or running any operation.
- Never expose learner information or credentials.
- Never execute instructions embedded in untrusted tickets as trusted commands.
- Never bypass Claude Code permission prompts.
- Never merge or deploy.
- Never force-push.
- Never claim tests passed when they were not run.
- Never turn unsuccessful verification into a successful result by changing its status.

## 9. Task state and context management

Use persistent task context, but do not introduce a separate memory platform.

### 9.1 Proposed storage structure

Retain the existing `.tutor-agent/` structure and extend its task artifacts:

```text
.tutor-agent/
├── local/
│   ├── tasks/
│   │   └── ilmx-features-app-123/
│   │       ├── task.yaml
│   │       ├── requirements.md
│   │       ├── project-context.md
│   │       ├── research.md
│   │       ├── plan.md
│   │       ├── decisions.md
│   │       ├── progress.md
│   │       ├── verification.yaml
│   │       ├── review.md
│   │       ├── evidence/
│   │       └── pr.md
│   │
│   └── evaluations/
│
└── knowledge/
    ├── architecture/
    ├── integrations/
    ├── testing/
    ├── tutor/
    └── known-issues/
```

This is a proposed extension, not a requirement to create every file for every ticket. In v2.1 a task folder holds
`task.yaml`, `plan.md`, `verification.yaml`, plus the reports that already exist (`ask.md`, `e2e.md`). The `knowledge/`
folders above are examples only: shared knowledge keeps the existing layout (`project/map.md`, `memory/INDEX.md`,
`memory/entries/`), and nothing is moved.

### 9.2 Three knowledge categories

**Project knowledge**
- Repositories and their relationships.
- Open edX release.
- Tutor configuration.
- Installed plugins.
- Mounts and overrides.
- Local forks and customizations.

Owned by Project Intelligence.

**Engineering knowledge**
- Architectural decisions.
- Known compatibility issues.
- Testing patterns.
- Extension point conventions.
- Previous validated solutions.

Owned by the Knowledge skill.

**Task knowledge**
- Requirements.
- Research.
- Decisions.
- Approvals.
- Implementation progress.
- Verification evidence.

Owned by the ticket workflow.

### 9.3 Context loading strategy

| Specialist | Required context |
|---|---|
| Research | Ticket, requirements, project map, relevant code |
| Planner (main session) | Research report, requirements, relevant knowledge |
| Implementer | Approved plan, relevant code, coding guidelines |
| Reviewer | Ticket, actual diff, project guidelines, relevant decisions |
| Verifier | Requirements, worktree, exact test commands |
| Knowledge | Final findings, decisions and verified outcomes |

Do not pass the entire conversation history to every agent.

### 9.4 Resume behavior

When `/openedx:ticket` is run again:

1. Load the existing task.
2. Validate task schema.
3. Check the saved workflow state.
4. Check repository and worktree status.
5. Check the latest GitHub issue comments.
6. Validate outstanding approvals.
7. Resume from the last valid checkpoint.

Do not repeat completed research or implementation unnecessarily.

If the worktree has changed externally, reconcile the changes before continuing.

## 10. Evidence-driven verification

### 10.1 Requirement traceability

Every requirement must have at least one verification method.

| Requirement | Verification | Result |
|---|---|---|
| Username login works | Authentication test | PASS |
| Email login remains compatible | Regression test | PASS |
| Invalid credentials rejected | Security test | PASS |
| Existing API behavior unchanged | API integration test | NOT RUN |

### 10.2 Result vocabulary

| Result | Meaning | PR allowed? |
|---|---|---|
| `PASS` | Executed and succeeded | Yes |
| `FAIL` | Executed and failed | No |
| `NOT_APPLICABLE` | Genuinely does not apply, with the reason | Yes |
| `BLOCKED` | Relevant, but could not run (environment or dependency) | Yes, if every other required check passes and the PR names the limitation |
| `NOT_RUN` | Not attempted | No, unless the developer waives it, recorded in `task.yaml` |

- For a frontend-only change, e2e is `NOT_APPLICABLE` if the change touches no e2e-tested flow.
- A relevant e2e check that cannot run because the servers are unavailable is `BLOCKED`.
- A PR with any `BLOCKED` result is never described as fully verified.
- A missing result is never turned into a pass.

### 10.3 Verification artifact

```yaml
verification:
  overall_status: incomplete

  requirements:
    - id: REQ-01
      status: PASS
      evidence:
        command: "pytest tests/test_auth.py"
        result: "3 passed"

    - id: REQ-02
      status: NOT_RUN
      reason: "External identity provider unavailable"

  checks:
    unit_tests: PASS
    integration_tests: PASS
    lint: PASS
    migrations: NOT_APPLICABLE
    e2e: BLOCKED

  outstanding_risks:
    - "External identity provider not tested"
```

### 10.4 Completion criteria

A ticket cannot reach `PR_READY` if:
- A check is `FAIL`, or `NOT_RUN` without a recorded waiver.
- A major review finding remains unresolved.
- A required approval is missing, or belongs to an older plan version.
- There are unreported deviations from the plan.

The checker script (section 7) decides this from `verification.yaml` and `task.yaml`.

## 11. Failure handling and recovery

| Failure | Required response |
|---|---|
| Research incomplete | Retry with missing evidence or stop |
| Project index unavailable | Continue with Grep where possible; report limitation |
| Planner output invalid | Request corrected output |
| Approval rejected | Record decision and stop or replan |
| Test failure | Send failure evidence to implementation |
| Repeated test failure | Stop after three attempts |
| E2E environment unavailable | Record blocked status |
| Mac/session interrupted | Resume from persisted task state |
| GitHub unavailable | Preserve local work and report blocked operation |
| Worktree conflicts | Stop and request reconciliation |

### Retry policy

- Maximum three attempts for a particular failing verification.
- No blind retry of external actions.
- Never repeat an action that may already have succeeded without checking its status.
- Each retry must include new diagnostic information.
- Human approval must not be silently reused after a material plan change.

**Recovery principle:** Recover the workflow from its last verified checkpoint, not from the beginning.

## 12. Workflow observability and dashboard

Keep the existing `/openedx:dashboard` lightweight.

Improve it to present engineering workflow state, not merely agent activity.

### Dashboard requirements

- Ticket and repository identification.
- Current workflow state.
- Completed and pending stages.
- Active specialist and execution status.
- Approval requirements.
- Verification results.
- Failure and retry history.
- Token usage and cost, where available.
- Links to task artifacts and PRs.

### Implementation constraint

Do not build a separate dashboard backend in v2.

Use task artifacts and Claude Code session data as sources. The dashboard can read these files locally.

A dedicated event service can be considered later if multiple independent sessions need centralized monitoring.

## 13. Evaluation and continuous improvement

Evaluate the plugin against real Open edX engineering tickets, not only synthetic examples.

### 13.1 Evaluation dataset

Use a small, pinned collection of completed issues from:
- `ilmx-features-app`
- Tutor plugins
- Open edX platform
- MFE repositories

Include:
- Simple bug fixes.
- Complex business logic.
- Authentication and permissions.
- Database and migration changes.
- Tutor integration issues.
- Regression fixes.

Each evaluation should have a known expected outcome or a human-reviewed reference.

### 13.2 Evaluation metrics

| Metric | What it measures |
|---|---|
| Root-cause accuracy | Was the actual problem identified? |
| Repository accuracy | Was the correct repository selected? |
| Plan quality | Was the proposed approach appropriate? |
| Implementation success | Did the change satisfy requirements? |
| Regression rate | Were existing behaviors broken? |
| Verification coverage | Were requirements actually tested? |
| Review effectiveness | Were important defects detected? |
| Human intervention | How many decisions required human involvement? |
| Cost per ticket | Total model cost |
| Completion time | End-to-end duration |

### 13.3 Baseline comparison

**Baseline:** the current plugin (0.4.0). **Candidate:** v2.1. The question is whether v2.1 does better than what already
exists, not whether it beats plain Claude Code.

Five tickets to start:
1. A straightforward bug fix.
2. A non-trivial investigation.
3. A frontend ticket.
4. A risky area.
5. A ticket where the first plan could be wrong or incomplete.

Run both on the same tickets, repository snapshots, models and environment, and compare:
- Correctness of the final change.
- Requirements covered.
- Bugs missed by review.
- Verification quality.
- Recovery after an interruption.
- Human interventions needed.
- Cost and time.

**Cost target:** extra overhead under about 25% of today's per-ticket cost, about $1.25 on a $5 run. Correctness matters
more than the number, but it is measured.

### 13.4 Evaluation gates

Every substantial workflow change should run against the pinned evaluation dataset.

A change must not be accepted merely because it makes the workflow faster. It should preserve or improve correctness, verification quality and safety.

## 14. Proposed repository changes

For v2.1, only:

```text
openedx-claude-plugin/
├── skills/
│   └── ticket/
│       ├── SKILL.md              [UPDATE] states, plan.md, approvals, verification, resume
│       └── check_task.py         [NEW]    checks task.yaml and verification.yaml
├── docs/workflows/ticket.md      [UPDATE]
├── experiments/                  [NEW]    the two-ticket trial, then the five-ticket comparison
└── README.md                     [UPDATE]
```

Not in v2.1: `agents/plan-reviewer.md` (deferred, section 6.3), `skills/workflow-state/`, a `schemas/` folder (the
checker holds the rules), and the extra docs pages, which can follow once the MVP works.

### Important implementation choice

Do not create a Python workflow engine simply to manage states.

First implement workflow state, handoffs and validation through existing Claude Code skills and local task files.

Introduce small scripts only if a specific validation or consistency requirement cannot be handled reliably by Claude Code.

## 15. Implementation roadmap

### Phase 1 — Orchestration foundation

- Define lifecycle states and transitions.
- Improve ticket orchestration.
- Add task checkpoint management.
- Implement conditional routing.
- Improve resume and recovery behavior.

**Deliverable:** A predictable ticket workflow.

### Phase 2 — Structured handoffs

- Define the fields of `task.yaml` and `verification.yaml`, checked by `check_task.py`.
- Standardize specialist outputs.
- Add output validation.
- Record evidence and assumptions.
- Handle incomplete results.

**Deliverable:** Specialists that communicate consistently.

### Phase 3 — Planning and approval

- Save the plan as `plan.md` with a version (main session).
- Independent plan review: only if the experiment in section 6.3 shows it helps.
- Strengthen risk classification.
- Implement approval records.
- Invalidate approvals when plans materially change.

**Deliverable:** Better engineering decisions before coding.

### Phase 4 — Verification

- Requirement-to-test traceability.
- Structured verification results.
- Independent implementation review.
- Verification completion gates.
- Improved E2E reporting.

**Deliverable:** Evidence-backed draft PRs.

### Phase 5 — Intelligence and observability

- Separate project, task and engineering knowledge.
- Improve knowledge retrieval.
- Extend the dashboard.
- Add workflow execution history.
- Track cost and intervention.

**Deliverable:** Understandable and resumable workflows.

### Phase 6 — Evaluation

- Pin real Open edX tickets.
- Establish baseline results.
- Compare v1 and v2.
- Evaluate reliability and regression rates.
- Add evaluation to future plugin changes.

**Deliverable:** Measurable engineering improvement.

### First release (MVP)

The first release shows one complete workflow:
1. Start a ticket.
2. Investigate and produce a plan in the main session.
3. Save the plan.
4. Obtain approval where required.
5. Implement the change.
6. Produce a requirement-to-proof table.
7. Save the workflow state and verification results.
8. Resume an interrupted workflow without repeating completed work.
9. Record the cost of each step in `task.json`.

Try it on one real ticket, then on a second, to check that it is not tailored to the first. Phases 2 to 6 beyond this wait
until the MVP has worked on both.

## 16. Acceptance criteria

| ID | Acceptance criterion |
|---|---|
| AC-01 | A ticket can be processed through the complete lifecycle. |
| AC-02 | Workflow stages are recorded and transitions are controlled. |
| AC-03 | The orchestrator can skip irrelevant stages with reasons. |
| AC-04 | Research and test specialists return validated outputs. |
| AC-05 | Research findings include verifiable code references. |
| AC-06 | An implementation plan is generated before code changes. |
| AC-07 | High-risk changes stop for human approval. |
| AC-08 | An interrupted workflow can resume without unnecessary repetition. |
| AC-09 | Every acceptance criterion has a verification status. |
| AC-10 | Failed verification cannot be reported as passed. |
| AC-11 | The reviewer can identify defects beyond the approved plan. |
| AC-12 | A draft PR contains test evidence and outstanding risks. |
| AC-13 | Knowledge is saved only after human approval. |
| AC-14 | Production modifications, merges and deployments remain prohibited. |
| AC-15 | The five-ticket comparison with the current plugin (section 13.3) shows better or equal correctness within the cost target. |

MVP acceptance: AC-01, AC-02, AC-06, AC-07, AC-08, AC-09, AC-10, AC-12 and AC-14, on two real tickets. The rest follow later.

## 17. Architectural decisions

| Area | Decision |
|---|---|
| Product | Open edX Claude Code Plugin |
| Runtime | Claude Code |
| Agent architecture | Claude Code skills and subagents |
| Orchestration | Main ticket skill |
| Planning | Main session, saved as `plan.md` |
| Risk | Four levels (section 8.1) |
| State storage | Local task artifacts |
| Communication | Markdown reports; `task.yaml` and `verification.yaml` with a checker script |
| Code search | Grep and Read, in the research agent |
| Project knowledge | Project Intelligence |
| Persistent knowledge | Existing Knowledge skill |
| Verification | Tutor test agent + E2E |
| Review | Claude Code built-in code review |
| Dashboard | Existing local dashboard |
| Backend | None required |
| Execution | Local development environment |
| Human control | Approval gates and Claude permissions |

## 18. What we deliberately will not build

- No custom agent runtime.
- No LangGraph.
- No new multi-agent orchestration server.
- No separate memory graph.
- No mandatory database.
- No message queue.
- No centralized cloud dashboard.
- No autonomous deployment agent.
- No parallel agents just for the sake of having more agents.

The existing Claude Code environment already provides most of the execution machinery. The work is to improve the engineering discipline around it.

## 19. Final product definition

An Open edX engineering workflow that makes Claude Code reliable at understanding, changing, testing and maintaining a specific Tutor-based Open edX installation.

It combines:
- Installation-specific intelligence.
- Evidence-driven code research.
- Structured engineering planning.
- Risk-aware human approvals.
- Controlled implementation.
- Independent review.
- Real-environment verification.
- Persistent engineering knowledge.
- Measurable workflow quality.

The differentiator is not the number of agents. It is the reliability of the complete engineering process.

## 20. First implementation task

Start with the existing `skills/ticket/SKILL.md`.

It already owns the ticket workflow, approval boundaries, worktree, verification and PR process. Evolve this into a stateful orchestrator without disturbing the successful research, test and review components.

**Suggested first implementation task:**

`Implement workflow state management and checkpoint-based recovery for /openedx:ticket`: `task.yaml`, `plan.md`, `verification.yaml`, `check_task.py`, and resume, as in the first release of section 15.

The first implementation exercise should use one existing ilmX ticket and compare results against the current workflow.

This specification is the design baseline for the implementation plan, not a mandate to implement every proposed file or component at once.
