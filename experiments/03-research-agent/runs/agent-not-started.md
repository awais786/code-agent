# Plan: refuse sign-ups with undeliverable email addresses (Issue 18)

**Risk: high.** This touches registration, learner emails, a secret and platform settings, so it needs your approval before any code is written. I changed no code.

## Summary

Do the check in `ilmx-features-app`, inside the registration extension form that ilmX already uses. Add the API key setting in `tutor-contrib-ilmx`. `edx-platform` and `frontend-app-authn` need no change.

## Requirements

1. If Emailable says `undeliverable`, no account is created, and the message "The email address provided is not a real email." appears under the email field.
2. `deliverable`, `risky`, `unknown` and any unexpected state are allowed.
3. If Emailable times out, fails or returns nonsense, sign-up still works.
4. Without a key, no call is made and sign-up behaves as it does today.
5. The key and the learner's email never reach the repository, the logs or the browser.
6. Only self-registration can trigger a call, because each call costs money.

## How sign-up works now

- The page posts to `RegistrationView.post`. It runs the `StudentRegistrationRequested` filter, then the duplicate check, then creates the account.
- ilmX already sets `PROFILE_EXTENSION_FORM` to `IlmxProfileExtensionForm` (`ilmx_features_app/settings/common.py:14`).
- The platform passes that form **all** submitted data, including the email (`register.py:208`). It merges the form's errors and raises before saving any user (`student/helpers.py:684-689`).
- The error returns as a 400 of the form `{"email": [{"user_message": …}]}`. The sign-up page already shows that under the email field (`RegisterContext.tsx:141`, `RegistrationPage.jsx:359`).

## Options

| Option | Verdict |
|---|---|
| **A. Extension form adds an `email` error** | **Recommended.** Gives a real field error with no fork. |
| B. Filter raises `PreventRegistration` | The obvious hook, but it fails requirement 1. The platform returns the text as `error_message`, not `email` (`register.py:600-602`), and the page shows nothing under the field. |
| C. Patch `edx-platform` or fork the sign-up page | Works, but ilmX does not fork the platform, and production images use the stock sign-up page (`AUTHN_FORK = None`). |
| D. Check in the on-blur validation API | Can be bypassed by posting directly, and would spend credits on every blur. |

## Changes

### 1. `ilmx-features-app` (PR 1)

**`core/emailable.py` (new):** `is_undeliverable(email) -> bool`
- Returns `False` without a call if `ILMX_EMAILABLE_API_KEY` is empty.
- Calls `GET https://api.emailable.com/v1/verify` with a timeout of about 3s to connect and 6s to read, and no retries.
- Sends the key in the `Authorization` header, not the URL, because `requests` exceptions can include the full URL.
- Returns `True` only for a 200 response whose JSON `state` is `undeliverable`.
- Allows the sign-up on network errors, any other status (including out of credit or "try again"), invalid JSON or a missing state. It logs only the status or exception class, never the exception text, key or email.

**`core/pipeline.py`:** add a small filter step, `MarkRegistrationRequest`, that sets a flag on the current request. It is needed because the account settings API uses the same form and passes on any field name a signed-in user sends (`user_api/accounts/forms.py:46-86,121`). Without the flag, that user could send `email` there and spend your Emailable credits.

**`core/forms.py`:** override `full_clean()` in `IlmxProfileExtensionForm`. After the normal validation, call the check only if:
- the form is bound and has no errors of its own;
- the request carries the flag;
- the email is well formed.

If the address is undeliverable, set `self._errors["email"]` directly. Two traps here:
- Do not add an `email` form field. The platform reads this form's fields to build the sign-up page.
- Do not use `add_error("email", …)`. Django raises `ValueError` when the form has no such field.

I confirmed both the direct assignment and the `add_error` failure in a throwaway Django 5.2 script.

**Settings and docs:**
- `settings/common.py`: register the new filter step.
- `core/settings/common.py`: add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.
- `README.md`: add the setting and the new behaviour.

### 2. `tutor-contrib-ilmx` (PR 2)

- **`tutorilmx/plugin.py`:** add the default `"EMAILABLE_API_KEY": ""`, with a comment that the real value never goes in the repository.
- **`patches/openedx-lms-common-settings`** (LMS only): set `ILMX_EMAILABLE_API_KEY` from the environment variable of the same name, falling back to the Tutor value.
  - On Kubernetes, `k8s.py` already loads the `ilmx-app-secrets` Secret as environment variables, which keeps keys out of `config.yml` and ConfigMaps.
  - No current setting reads its value this way, so this line is what connects them.
- **`README.md`:** document the setting.
- Do **not** add the key to `MFE_CONFIG`, which is public.

## Other ways in

| Route | Result |
|---|---|
| All registration URLs (v1, v2, legacy, `/create_account`), including mobile | Checked; they share one view |
| Google sign-up | Checked, because the learner can edit the email on the form |
| Admin panel and bulk CSV (`core/accounts.py`) | Not checked; it doesn't use this form |
| `auto_auth`, management commands | Not checked; test and operator tools |
| Account settings API | Never calls Emailable, because of the flag |
| Changing email after sign-up | Not checked; outside this ticket |

**Abuse:** a stranger could use sign-up to test addresses, but the existing limit of 60 attempts per 7 days per IP applies. Duplicate emails are rejected before the check, so they cost nothing.

## Tests

Mock all HTTP calls. `ilmx-features-app` CI requires 100% line and branch coverage.

| Req. | Test |
|---|---|
| 1 | Post to the v2 registration URL with `undeliverable`: 400, exact message under `email`, no `User` or `LearnerProfileExtra` row. Repeat on v1. |
| 2 | `deliverable`, `risky`, `unknown` and a new state each create the account. |
| 3 | Timeout, connection error, 249, 402, 429, 500, invalid JSON and non-object JSON each create the account. |
| 4 | With no key, the account is created and HTTP is never called. |
| 5 | On failure, the logs contain neither key nor email, and the key is not in the URL. In the Tutor plugin: default empty, Tutor value rendered, environment value wins, key absent from MFE settings. |
| 6 | No call from the account API with an `email` entry, admin account creation, a duplicate email, a malformed email or a missing status. The form's field list is still only `status`. |

Update `tests/test_core.py` and `tests/test_settings.py`, which assert the exact list of filter steps. Extend `test_secrets_and_ids_default_empty` in the Tutor plugin.

Before release, try one undeliverable address in a browser on staging.

## Rollout

1. Branch from `develop` in both repositories (for example `feat/18-emailable-check`), with each PR into `develop`. Merge PR 1 first; either is harmless alone.
2. Rebuild and deploy the `openedx` image. No migration or MFE rebuild is needed.
3. Add `ILMX_EMAILABLE_API_KEY` to the secret store behind `ilmx-app-secrets`. For non-Kubernetes sites, use `tutor config save --set`. Then restart the LMS.
4. Watch for Emailable warnings in the logs, and set a low-credit alert. When credit runs out, checks stop silently apart from those warnings.

To turn it off, remove the key from wherever it was set and restart. Existing accounts are unaffected.

## Known trade-offs

- During an Emailable outage, each sign-up can wait about 9 seconds and hold an LMS worker.
- The call runs inside the registration database transaction, before any write. The platform's optional leaked-password check sits in the same place.
- The page also shows its usual "check your responses" banner above the form.
- Urdu users see the message in English, because the app has no translation files.

## Decisions for you

I assumed the recommended answer for each:

1. **Should admin and bulk-created accounts be checked?** Recommended: no. The ticket is about people signing up, and a large CSV would be slow and costly.
2. **Is sending learner emails to Emailable covered by your privacy policy?** Recommended: confirm this before adding the production key.

## Not checked

- **Emailable's API details:** auto mode blocked my attempt to read its public docs. Header authentication and the 249 "try again" status are from memory, so confirm them first. If the header isn't supported, send the key as a parameter; the logging rule already covers that.
- **`develop` and existing work:** the local copies are single-commit snapshots without that branch, so I couldn't look for related branches or PRs. Recheck line numbers on `develop`.
- **Tests and the running site:** I ran no project tests and did not inspect a live site. If an operator has overridden `PROFILE_EXTENSION_FORM`, this check would not run.
- **Process:** I researched this directly instead of using the ticket skill's research agent.