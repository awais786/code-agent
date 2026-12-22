# Plan: refuse sign-up when Emailable says the address is undeliverable (Issue 18)

This is planning only: I changed no code and ran no tests. **Risk is high** because it touches registration, learner emails, a secret and a paid outside service, so someone should approve this plan before coding starts.

## Current behaviour
- Nothing checks whether an address can receive mail. The sign-up page posts to `RegistrationView.post`, which runs these steps in order (`edx-platform/openedx/core/djangoapps/user_authn/views/register.py:561-615`):
  1. Rate limit
  2. **`StudentRegistrationRequested` filter**
  3. Duplicate check
  4. Country check
  5. Account creation
- `ilmx-features-app` already adds a step to that filter, `DefaultCountryOnRegistration`. The filter runs before the database transaction opens, so a slow HTTP call there holds no transaction.
- **A filter refusal alone can't show the message under the field.** `PreventRegistration` always returns `{"error_message": ...}` (`register.py:600-605`), and the sign-up page only shows an error under a field when the key is that field's name (`RegisterContext.tsx:141-151`).
- **The registration extension form can.** Its errors are merged with the normal ones before any user is saved (`common/djangoapps/student/helpers.py:683-689`). They return as a 400 with `{"email": [{"user_message": "..."}]}`, which the page shows under the email field.

## Design
**Recommended:** a filter step makes the call and leaves a marker in the form data. The existing `IlmxProfileExtensionForm` turns that marker into the `email` error.

| Rejected option | Why |
|---|---|
| Filter with `PreventRegistration` only | Blocks the account, but the learner sees no message |
| Call Emailable inside the extension form | Runs inside the open transaction |
| Call it from the validation endpoint | Pays for checks while people type, and doesn't block account creation |
| Patch `edx-platform` or fork the sign-up MFE | Not needed, and adds work at every upgrade |

## Changes

### 1. `ilmx-features-app`: the behaviour
This is where the team's registration code already lives.

- **`ilmx_features_app/core/emailable.py` (new):** `is_undeliverable(email)`
  - With no key, it returns `False` and makes no call.
  - It returns `True` only for HTTP 200, a JSON object and `state == "undeliverable"`. Everything else lets the person sign up: risky, unknown, new states, 249, 4xx/5xx, bad JSON, timeout or connection error.
  - It uses `timeout=(2, 5)` with no retry, and catches `requests.RequestException` and `ValueError`.
  - It logs only the status code or exception class. Exception text can contain the URL, and so the key and email. Don't copy the logging in `core/mixpanel.py`, which prints the exception.
  - Send the key in a header or POST body if Emailable supports it, not in the URL.
- **`core/pipeline.py`:** new step `RefuseUndeliverableEmail`
  - Always remove any `ilmx_email_undeliverable` value sent by the client.
  - Skip the call if the email is missing, malformed or already registered (`email_exists_or_retired`). The platform's own errors cover those cases, and this avoids paying for them.
  - Set the marker when the address is undeliverable.
- **`core/forms.py`:** add `clean()` to `IlmxProfileExtensionForm`
  - If the marker is set, assign the exact text "The email address provided is not a real email." to `self._errors["email"]`, wrapped for translation.
  - `add_error("email", ...)` would raise an error because the form has no such field. Don't add the field either, as this form also describes the sign-up page.
- **`settings/common.py`:** register the step after `DefaultCountryOnRegistration`, using `_add_filter_step`.
- **`core/settings/common.py`:** add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.
- **`README.md`:** add the setting and the filter step.

### 2. `tutor-contrib-ilmx`: the secret
Deployment settings live here.

- **`tutorilmx/plugin.py`:** add `"EMAILABLE_API_KEY": ""` to the defaults. It becomes `ILMX_EMAILABLE_API_KEY`.
- **`tutorilmx/patches/openedx-lms-common-settings`:** read the environment first, then the Tutor value:
  ```python
  import os
  ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
  ```
  On Kubernetes, `k8s.py` already loads app secrets as environment variables to keep them out of `config.yml` and ConfigMaps.
- **Never add it to an `mfe-*` patch.** Those values are public.
- **`README.md`:** document the setting.

No changes to `edx-platform`, `frontend-app-authn`, `ilmx-adminpanel` or `openedx-org-membership`.

## Other ways to create an account

| Route | Checked? |
|---|---|
| Sign-up page and all registration API versions | Yes |
| Google sign-up (finishes on the same page), and mobile sign-up through this API | Yes |
| Admin panel, single and bulk (`core/accounts.py`) | No: staff action, and it would add cost and delay per row |
| Instructor CSV, Django admin, LTI, management commands | No |
| Email change on an existing account | No: a confirmation link must be opened first |

**Abuse:** strangers can trigger paid checks and learn whether an address is deliverable. The existing limit of 60 sign-up attempts per IP per 7 days caps this per IP, but not across many IPs.

## Tests

**`ilmx-features-app`** (CI needs 100% line and branch coverage). New `tests/test_emailable.py`, with HTTP mocked:

| Requirement | Test |
|---|---|
| Refused, no account | POST to the v2 endpoint with `undeliverable`: 400 and no `User` row |
| Exact message on the field | `email[0].user_message` equals the text |
| Other states allowed | deliverable, risky, unknown, unrecognised, missing state, 249 |
| Emailable down or slow | Timeout, connection error, 4xx, 5xx, bad JSON, non-object JSON: account created, and a timeout was passed |
| No key | No HTTP call, sign-up works |
| No wasted calls | None for missing, malformed or existing emails |
| Secret and email stay private | Neither appears in logs, even when the exception text contains both |
| Can't be forged, no side effects | Client-sent marker ignored; normal profile edits still work |

- The endpoint tests need `django_db(transaction=True)`, because account creation refuses to run inside another transaction. Clear the cache between them, as the test rate limit is 5 per minute.
- Update `tests/test_core.py` and `tests/test_settings.py`, which assert the exact filter list.

**`tutor-contrib-ilmx`** (90% coverage gate)
- In `tests/test_plugin.py`, add the key to the "secrets default empty" test.
- In `tests/test_render.py`, cover an empty key, a Tutor value, the environment taking priority, and the key being absent from MFE settings.

**By hand in a browser:** check the message under the email field, for both normal and Google sign-up. The page also shows its usual "We couldn't create your account" banner.

## Rollout
1. Open one PR per repository, each branched from `develop` into `develop`, for example `feat/18-emailable-check`.
2. Merge and deploy `ilmx-features-app` first. It does nothing without a key. Rebuild the openedx image if the package is pip-installed; if it is mounted, a restart is enough.
3. Deploy `tutor-contrib-ilmx`, then run `tutor config save` and restart the LMS.
4. Set the key per environment: in the `ilmx-app-secrets` source on Kubernetes, or with `tutor config save --set` elsewhere. Try staging first.
5. To turn it off, clear the key and restart.

There are no migrations or MFE rebuild, and existing accounts are unaffected.

**Check the deploy branch:** the `ilmx-features-app` README installs from `ilmx/verawood-main`, so merging to `develop` may not deploy anything by itself.

## Decisions I assumed
- **Privacy:** learner emails go to a third party. Get the site owner's approval and check the privacy notice before setting the production key.
- **Timeout:** about 5 seconds. Shorter lets more bad addresses through; longer ties up LMS workers during an outage. `requests` limits each read rather than the total, so a trickling reply could take longer.
- **Spending:** set a low-balance alert at Emailable. Resubmitting the form pays for another check; add a short cache or a daily cap only if cost becomes a problem.

## Not checked
- **Emailable's documentation:** whether it accepts the key in a header or POST body, its own timeout option, what 249 means, and test keys. Confirm these before coding. Auto mode blocked the command that would have fetched it.
- **The `openedx-filters` source**, which was in the same blocked command. The plan doesn't rely on its error handling.
- **The live site's setup:** auto mode blocked `tutor-root/config.yml`, which can hold secrets. Enabled plugins, mounts and overrides are therefore unknown. If production replaces `PROFILE_EXTENSION_FORM`, the marker is ignored and undeliverable addresses still get through.
- **Branches and history:** the local copies are single-commit snapshots with no `develop` branch, so I couldn't look for existing work or PRs.
- **Mobile apps:** how they display this error.