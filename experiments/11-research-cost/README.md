# Does the code index make research cheaper?

**Question:** does codegraph lower the cost of an equally accurate research report, compared with a well-tuned Grep and Read?

**Answer:** no, not in this trial. The index was removed from the plugin in 0.8.0.

## Results

One run each on Sonnet, $3.88 in all. Scores are against the answer key, given without seeing the setup.

| Ticket | Setup | Cost | Score | Steps | Files read | Index calls |
|---|---|---|---|---|---|---|
| Deactivated accounts | A, its index switched off by a fault in the runner | $0.56 | 21 of 22 | 12 | 17 | 1, failed |
| | B | $0.60 | 21 of 22 | 9 | 20 | no index |
| | C | $0.63 | 21 of 22 | 12 | 19 | 0 |
| | D | $0.68 | 21 of 22 | 11 | 19 | 0 |
| Undeliverable emails | A | $0.46 | 19 of 20 | 10 | 14 | 2 |
| | B | $0.46 | 17 of 20 | 9 | 13 | no index |
| | C | $0.49 | 17 of 20 | 9 | 14 | 0 |
| | D | not run: the budget of $5 was used up | | | | |

- Offered an index for callers and impact, the agent never used it (C and D, three runs).
- Told to use it first (A, emails), it read half as many characters with Read, and got 50,000 characters from two index
  answers instead. The cost was the same as B's.
- A's two more points are one run's difference, not evidence.
- B's instructions saved nothing over A's either, so the shipped agent keeps its own, without the index.
- Research costs about $0.50 whichever way the agent searches. Savings have to come from the rest of a ticket.

Limits: one run for each setup and ticket, so only a large difference would show. Setup D's tool was offered but never used,
so it was not really tested. Whoever wrote the keys also scored the reports. The first ticket's runs were not kept in full,
so a search outside its workspace cannot be ruled out.

## The tools without Claude

"Who calls this function?" for 20 functions, on the site's plugins and the platform. The reference is Python's syntax tree.

| Tool | Right files | Wrong files | Test files listed | Characters in all |
|---|---|---|---|---|
| Grep | 188 of 188 | 1 | 5 | 48,203 |
| codegraph 1.6.7 | 188 of 188 | 4 | 117 | 70,820 |
| codebase-memory-mcp (built from source, 246ccba41) | 187 of 188 | 1 | 4 | 41,674 |
| code-review-graph 2.3.7 | 89 of 188 | 3 | 46 | 280,784 |

Sixteen of the names are defined only once, which suits Grep. codebase-memory-mcp found no callers of
`Registration.activate`, which has five. codegraph does not link a Django signal to its receivers.

## Method, written before the runs

| Setup | Instructions | Tools |
|---|---|---|
| A | [`agent-a.md`](agent-a.md), the agent of 0.7.1: the index first | Read, Grep, Glob, and codegraph 1.6.7 with its defaults, as in version 0.7.1: only `explore` |
| B | [`agent-b.md`](agent-b.md): files before lines, outline before reading, look for signals, filters, plugins and URLs | Read, Grep, Glob |
| C | [`agent-c.md`](agent-c.md): B, plus the index for callers and impact only | As B, and codegraph 1.6.7's `callers`, `impact`, `search`, `node` |
| D | [`agent-d.md`](agent-d.md): the same as C, with codebase-memory-mcp (added before the runs) | As B, and its `trace_path`, `search_graph`, `get_code_snippet`, `list_projects` |

- **Tickets:** two whose fix is merged, on a site with its own plugins and the stock platform (release/verawood.2), in copies
  from before the fix. The code is private, so the prompts, answer keys and reports stay out of this repository.
- **Runs:** planned as four for each ticket and setup. A first round of one each was agreed instead, with a cap of $5.
- **Accuracy:** an answer key for each ticket, written first. Reports are scored under random names. Some items are musts: a
  report that misses one fails.
- **Measured:** cost, tokens, characters returned by tools before the report, steps, calls, and `path:line` references that do
  not exist.

## How it is decided

1. A setup counts only if its reports are as accurate as A's: no more failed reports, and a median score at most one point lower.
2. The index stays if C's median cost is at least 15% below B's on **both** tickets. Otherwise the simpler setup wins, and
   the index leaves the plugin.
3. B replaces the shipped agent if it is cheaper than A on both tickets, or as cheap and more accurate.
4. If the reports of every setup miss the same kind of link (signals, Studio's routes, plugins), that is the case for a small
   script that lists how a feature is wired. Nothing is built for it before then.

Two tickets, one site, one release. The site's plugins are small; the platform is large. The cost of building the
feature afterwards is not measured: how much code the main session reads again after a report is the next thing to test.

## Run it

`python3 run.py plan <trial folder>` says what is missing; `run` costs money and needs `--budget`. See the top of
[`run.py`](run.py). Tests: `python3 -m unittest experiments/11-research-cost/test_run.py`.
