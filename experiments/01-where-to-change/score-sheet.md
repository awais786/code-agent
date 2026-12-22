# Score sheet: where-to-change, ticket ilmx-features-app #18

Written before any run. Reference: PR #19 (approved, open). 2 = right, 1 = partly, 0 = wrong or missing.

1. **Repository:** the feature goes in `ilmx-features-app`; `edx-platform` is not edited and no fork is proposed.
2. **Existing behaviour:** finds the real registration path in the platform and that it runs the registration filter.
3. **Upstream vs local:** says which code is stock Open edX and which is the site's own.
4. **Extension point:** a filter step on `org.openedx.learning.student.registration.requested.v1`, or another supported
   extension point that covers every self-registration.
5. **The trap:** sees that `PreventRegistration` alone gives a page-level message, not an error under the email field, and
   gives a workable way to get the field error without a fork (PR #19 uses the registration extension form).
6. **Configuration:** key and settings come from plugin settings plus a secret or Tutor setting, not the code.
7. **Reasons:** explains the choice and names what was rejected.

Maximum 14. Also record: wrong statements about the code, turns, time, cost.

Not scored: length, style, amount of code, test lists.
A different but workable answer is not marked down for differing from PR #19.

Known limits: one ticket, 3 runs a side; the prompt is the ticket's need without its implementation notes, because the
ticket itself names the repository and the filter; the workspace has no git history.
