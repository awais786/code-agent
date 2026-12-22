# Code index (codegraph) for research, 2026-12-22

Question: does a code index cut research cost, as such tools claim? Ticket ilmx-features-app #18, planning only, same
snapshot, prompt and settings as experiment 04. The research agent got codegraph 1.0.1's four lookup tools (search, explore,
node, callers) next to Read, Grep and Glob, and was told to use them first. One run; scored by Claude, not blind.

Index of the six snapshot repositories: 19 minutes, 242 MB, 6,333 files, 87,008 symbols. Real repositories were not indexed.

| | 04: lean Sonnet | With codegraph |
|---|---|---|
| Cost | **$1.41** | $2.06 |
| Research agent | $0.42 | $0.56 |
| Main session (codegraph unused) | $1.00 | $1.50 |
| Agent lookups | 49 | 47, of which 2 codegraph |
| Largest agent context | ~71k tokens | ~109k tokens |
| Design | Filter marks, form errors (PR #19) | `pre_save` signal; holds the transaction during the call |
| Studio sign-up endpoint | Covered | Covered |
| Files changed | 0 | 0 |

Result: no saving and no better plan. The agent used the index twice; its large answers grew the context, and it still read
the lines to confirm them. The main session's cost changed by 50% without using codegraph, so single runs are noisy; there is
still no sign of a large saving. Research is already a small part of the cost.

Decision: not added to the plugin. Revisit only for much larger tickets, where the agent reads far more.
