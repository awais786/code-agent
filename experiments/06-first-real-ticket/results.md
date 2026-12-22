# First real ticket, 2026-12-22

tutor-contrib-ilmx #9: new courses get a free `honor` mode and the default image. Result: draft PR
PakistanX/ilmx-features-app#25, branch `awais/new-course-defaults`, one commit.

| Stage | How | Cost | Time |
|---|---|---|---|
| Plan | Fresh clones; with and without the code index (experiment 05) | $1.60 (with index) | 5 min |
| Approval | Awais approved the plan and four recommended answers | | |
| Build to review stop | Real workspace, `/openedx:ticket` resumed from the saved plan, push blocked | $3.51 | 13 min |
| Push and draft PR | Done by Claude after Awais's yes | | |

Checked after the run: the developer's checkouts (including 15 uncommitted changes in `ilmx-features-app`) and the running
containers were unchanged. Full suite rerun independently: 929 passed, 100% line and branch coverage. The image is the stock
`pencils.jpg`, byte for byte.

Caught by the workflow beyond the plan: `honor` must use the site's currency (PKR), or a free course with a paid upgrade shows
a price instead of "Free". Studio checks run by hand, because CI only uses LMS settings.

Changes to the workflow from this run:
- Worktrees go in `<workspace>/.worktrees/`: this one landed in the workspace root, next to the repositories, and was indexed.
- Step 6 runs the covering tests under Studio settings when the change runs in Studio and CI is LMS-only.
- README cost section uses these numbers.
