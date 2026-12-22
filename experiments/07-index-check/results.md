# /openedx:index check on the real workspace, 2026-12-22

One run, Sonnet, auto mode, push and PR commands denied. $0.12, 20 s. Changed nothing: the workspace `.gitignore` and the
15 uncommitted changes in `ilmx-features-app` were the same afterwards.

Report: 527 files, synced. Missing: edx-platform (outside the workspace). Extra: ilmx-adminpanel 64, discover 38,
superpowers 33, ilmx-payments-woocommerce 27. It found that `ilmx-adminpanel` is not installed but defines the same name as
the admin panel inside `ilmx-features-app`, so a search could return the wrong code.

Wrong: it offered to hide those extras with the workspace `.gitignore`. They are separate git repositories, which codegraph
only hides through their own `.gitignore` (found while trying to hide `superpowers/`: full rebuilds kept all 33 files).
The skill now says so and offers no such line.
