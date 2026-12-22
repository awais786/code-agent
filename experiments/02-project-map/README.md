# Pilot: does the project map help?

1. `./make-copies.sh <ilmx-tutor> <platform checkout> <new folder>` builds the code from before each fix.
2. For each issue, generate a map from that copy with `/openedx:project-intelligence`. The current map is not used: it was
   made after the fixes.
3. Run each prompt twice without a map and twice with it as `CLAUDE.md`, in plan mode, with the same model. 8 runs.
4. Hide which side each answer came from, score with `score-sheet.md`, then have an engineer check the scores.
