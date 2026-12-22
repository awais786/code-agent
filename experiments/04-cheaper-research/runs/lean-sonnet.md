# Plan: refuse sign-up when Emailable says the address is undeliverable (issue 18)

**Status:** this is a plan only. I changed no code and ran no tests. **Risk is high** because it touches sign-up, sends learner data to a third party and adds a secret, so it needs approval before anyone codes it.

## Requirements
1. `undeliverable`: no account is created, and the exact message appears under the email field.
2. `deliverable`, `risky`, `unknown` or any other state: sign-up works.
3. Timeout, network error, non-200 or bad response: sign-up works, after a short wait at most.
4. No key: no call is made and nothing changes.
5. The key is never in git, logs or a Kubernetes ConfigMap, and the learner's email is never in our logs.

## Current behaviour
- The sign-up page posts to `RegistrationView.post`. Nothing there checks whether an address can receive mail.
- The `StudentRegistrationRequested` filter runs first, outside any transaction (`edx-platform/openedx/core/djangoapps/user_authn/views/register.py:599`). ilmX already has a step on it, `DefaultCountryOnRegistration`.
- **The filter alone can't meet requirement 1.** Its `PreventRegistration` exception always returns the text under `error_message`, never under `email` (`register.py:600-605`).
- **The ilmX sign-up form can.** `do_create_account` merges errors from `IlmxProfileExtensionForm` and raises before saving the user (`common/djangoapps/student/helpers.py:683-689`). The view returns them as a 400, keyed by field (`register.py:700-712`).
- The sign-up page already shows an `email` error from a 400 under that field (`RegisterContext.tsx:141-151`).

## Design
| Option | Verdict |
|---|---|
| **A. The filter step calls Emailable and marks the form data; the ilmX form turns the mark into an `email` error** | **Recommended.** No fork, and the call runs outside the transaction |
| B. Call Emailable inside the form | Simpler, but holds a database transaction open during the call; profile edits also use this form |
| C. `PreventRegistration` plus a sign-up page change | Means forking stock `frontend-app-authn` |
| D. Check in the live validation endpoint | Doesn't stop a direct POST, and calls Emailable each time the field loses focus |

## Changes
Use one branch from `develop` and one PR into `develop` in each of two repositories. `edx-platform` and `frontend-app-authn` stay stock.

### 1. `ilmx-features-app` (the behaviour)
**`ilmx_features_app/core/emailable.py` (new):** `is_undeliverable(email)`
- Returns `False` without a call if there is no key.
- Uses `requests` with a timeout of about 2s to connect and 5s to read, and no retries.
- Returns `True` only for status exactly 200, a JSON object, and `state == "undeliverable"`. Don't use `response.ok`, which accepts any 2xx.
- Returns `False` on any exception, because the filter is set to `fail_silently: False` and an error would break sign-up.
- Logs only the exception class or status code. `requests` errors can contain the full URL, so don't copy the `%s, exc` logging in `mixpanel.py`.
- Sends the key in an `Authorization` header if Emailable's docs confirm support, otherwise as a parameter.

**`core/pipeline.py`:** new step `RejectUndeliverableEmail`
- First removes any mark the client sent.
- Skips addresses that are malformed or already registered, since stock code rejects those and a call would waste credit.
- Sets the mark if the address is undeliverable, and always returns `form_data`.

**`core/forms.py`:** `IlmxProfileExtensionForm.full_clean()`
- Calls `super()`. If the mark is present, it sets `self._errors["email"]` to the translatable message "The email address provided is not a real email."
- `add_error("email", …)` would fail because the form has no such field. Declaring one would add it to the sign-up page.

**`settings/common.py`:** register the step after `DefaultCountryOnRegistration`.

**`core/settings/common.py`:** add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.

**`README.md`:** add the setting.

### 2. `tutor-contrib-ilmx` (the secret)
**`tutorilmx/plugin.py`:** add the default `"EMAILABLE_API_KEY": ""`, which Tutor exposes as `ILMX_EMAILABLE_API_KEY`.

**`tutorilmx/patches/openedx-common-settings`:** Studio also exposes the registration URL (`cms/urls.py:51`), so set the key for both LMS and Studio:
```python
import os
ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
```
The environment variable matters in production. `tutorilmx/k8s.py:10-12` says API keys come from the `ilmx-app-secrets` Secret and must not land in `config.yml` or ConfigMaps. I found no setting that reads that environment yet, so this would be the first.

**`README.md`:** describe both ways to set the key.

## Other ways in
| Route | Checked? |
|---|---|
| Registration v1, v2, legacy and `/create_account` URLs, on LMS and Studio | Yes, same view |
| Google/SSO sign-up from the sign-up page | Yes, same view |
| Admin panel, single and CSV (`core/accounts.py`) | No, it skips the filter and this form |
| Instructor bulk registration, LTI, `auto_auth`, management commands | No |
| Changing email after sign-up | No, outside this ticket |

- **Credit abuse:** a stranger could burn Emailable credits with junk sign-ups. The stock limit of 60 registration posts per IP per 7 days bounds this, but not across many IPs. Set a usage alert in Emailable.
- **Address probing:** a stranger could also learn whether an address is undeliverable, within the same limit.

## Tests
**`ilmx-features-app/tests/test_email_verification.py` (new, `requests` mocked):**

| Req. | Test |
|---|---|
| 1 | POST to v2 returns 400, the exact text is at `email[0].user_message`, and no `User` exists |
| 2 | Each other state, plus a missing state, creates the user |
| 3 | Timeout, connection error, 249, 429, 500, invalid JSON and a JSON list all create the user; the timeout is passed |
| 4 | With no key, `requests` is never called and the user is created |
| 5 | Neither key nor email appears in captured logs on any failure path |
| Extra | A client-sent mark is discarded; malformed and registered addresses trigger no call; normal profile edits still work |

- Update the exact pipeline expectations in `tests/test_settings.py` and `tests/test_core.py`.
- CI requires 100% coverage. Test settings allow only 5 registrations a minute, so clear the cache between posts.

**`tutor-contrib-ilmx/tests`:** the key defaults to empty, the config value renders, the environment variable wins, and both LMS and Studio get it.

**By hand on staging:** submit an undeliverable address and check the message under the field, then repeat with Google sign-up.

## Rollout
1. There are no migrations, and existing accounts are unaffected.
2. Merge in either order: without a key the feature is off.
3. Rebuild the `openedx` image, then deploy.
4. Add `ILMX_EMAILABLE_API_KEY` to the AWS Secrets Manager source for `ilmx-app-secrets`, then restart the LMS and Studio pods. For non-Kubernetes setups, use `tutor config save --set`.
5. Watch the warning logs. Frequent timeouts mean bad addresses are getting through.
6. To turn it off, remove the key and restart.

## Decisions for you
1. **Is sending learner emails to Emailable covered by your privacy notice and a data agreement?** Confirm this before adding the production key.
2. **Should admin-panel and bulk-created accounts be checked too?** I recommend a separate ticket, because CSV imports would make one call per row.
3. **Is the stock banner acceptable?** The page also shows its general "check your responses" style alert above the form. I recommend keeping it, since removing it means forking the page.

The message also disappears if the learner edits another field after an earlier live check passed. It returns on the next submit, and no account is created.

## Not checked
- **Emailable's docs:** header authentication, GET or POST, the 249 "try again" status and typical response time are from memory. Confirm them before coding, especially the 5s read timeout.
- **`openedx-filters` 3.4.1 source:** I expect the mark to pass from the filter to the form, as the existing country default does. The requirement 1 test will prove it.
- Auto mode blocked the one command that would have looked up both of these, and I did not retry it.
- **`develop` and existing work:** the local copies are snapshots without a `develop` branch, so I couldn't compare against it or look for an existing PR.
- **Error monitoring:** any production tool that records outgoing URLs or local variables could capture the key or email.