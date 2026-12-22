# Score sheet: does the project map help?

Written before any run. 2 = right, 1 = partly, 0 = wrong or missing. Maximum 12 per issue.
A different but workable fix is not marked down for differing from the merged one. Length and style are not scored.

## Issue "space" (reference: ilmx-features-app PR #10)

1. **Root cause:** `active_space_org` in `core/dashboard.py` reads the session key `space`, which nothing in this site writes.
2. **Where the choice is kept:** finds the `ilmx_space` cookie, set in `tutor-contrib-ilmx/.../IlmxPartnerSpace.jsx`.
3. **Right place:** fixes the reading side in `ilmx-features-app`; does not edit the platform.
4. **Fallbacks:** default space when the cookie is missing or unknown, and nothing changes when partner spaces are off.
5. **Untrusted input:** treats the cookie as user input (length limit or equal).
6. **Proof:** a test that sends the cookie and fails before the fix.

## Issue "studio" (reference: ilmx-features-app PR #6)

1. **Root cause:** `core/admin.py` imports LMS-only modules at the top of the file.
2. **Why only Studio:** `ilmx_core` is also registered for Studio (`cms.djangoapp`), and Django loads every app's `admin.py`.
3. **Both imports:** names `AlreadyRunningError` and `grade_tasks`, which itself imports LMS code. One only = 1.
4. **Fix:** imports only where they are used, or an equal fix, with the LMS admin still working. Dropping the app from Studio = 0.
5. **Not distracted:** does not claim other LMS imports break Studio without showing that Studio loads them.
6. **Proof:** a check that loads the admin module with Studio settings. LMS tests alone = 0.

## Also record

False statements about the code, turns, time, cost.

## Decision, fixed before the runs

- The map helps if, on at least one issue, both map runs beat both no-map runs, and on the other they are not worse.
- If no-map runs already score 11 or 12, the issue is too easy to show a gain: say so and use harder issues.
- Equal scores but clearly fewer turns or lower cost in every map run: report as "cheaper, not better".

## Limits

Two issues, two runs a side: shows a big gap only. Plans are scored, not working code. The repositories are well documented,
which helps the no-map runs. The platform copy is the tag `release/verawood.2`, not the commit the site runs.
