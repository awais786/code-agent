# Plan: refuse sign-ups with undeliverable email addresses (Issue 18)

**Status:** investigation only, no repository was changed. This is **high risk** because it touches registration, learner data and settings, so someone should approve the design before coding.

## Summary
- Do the check in the registration form extension that `ilmx-features-app` already owns, and read the key through `tutor-contrib-ilmx`.
- `edx-platform` and `frontend-app-authn` stay as they are. There are no migrations.
- This needs two PRs, one per repository.

## Requirements
1. `undeliverable` refuses the sign-up. No user, profile or registration row is created.
2. The exact message appears under the email field.
3. `deliverable`, `risky`, `unknown` or anything unexpected lets the sign-up through.
4. A timeout, outage, HTTP error or bad reply lets the sign-up through after a short wait.
5. With no key there is no network call and nothing changes.
6. The key and learners' emails never appear in code, logs or browser config.

## How sign-up works today
- The sign-up page posts to `/api/user/v2/account/registration/`, handled by `RegistrationView.post` (`user_authn/views/register.py:562`). It checks duplicates first (`:607`), then creates the account.
- `create_account_with_params` passes all submitted data, including the email, to the form named in `PROFILE_EXTENSION_FORM` (`register.py:208`). On this site that is `IlmxProfileExtensionForm` (`ilmx_features_app/core/forms.py`).
- `do_create_account` merges that form's errors and raises before it saves anything (`common/djangoapps/student/helpers.py:683-689`). The view returns them as a 400, keyed by field.
- The sign-up page already shows an error keyed `email` under the email field (`RegisterContext.tsx`, `backendValidations`). Its usual general alert also appears at the top.

## Options

| Option | Result |
|---|---|
| **Extension form (recommended)** | Gives an error on the email field, runs after the duplicate check, and uses a supported setting. |
| Registration filter (`StudentRegistrationRequested`) | The obvious hook, but **it fails requirement 2**. The view returns its message under `error_message`, not `email` (`register.py:600-605`), so the page shows only a general alert. It also runs before the duplicate check, so it would send existing learners' addresses too. |
| Patch or fork the platform or sign-up page | Works, but adds upkeep for no benefit. |

## Changes

### PR 1: `ilmx-features-app`

**New `ilmx_features_app/core/emailable.py`**, with one function, `is_undeliverable(email)`:
- Returns `False` straight away when `ILMX_EMAILABLE_API_KEY` is empty.
- Calls the API with `requests` and `timeout=(2, 4)`, with no retries.
- Returns `True` only for a 200 JSON reply whose `state` is exactly `undeliverable`.
- For anything else, logs a warning with only the error type or HTTP status. The text of a `requests` exception can contain the full URL, including the key and the email.

**`ilmx_features_app/core/forms.py`**: add `clean()` to `IlmxProfileExtensionForm`. It calls the API only if all of these are true:
- The request is a registration: `crum.get_current_request()` resolves to a URL name starting with `user_api_registration`, which covers all four routes.
- The form has no other errors.
- The email is present and well formed.

If the address is undeliverable, it sets the error directly:

```python
self.errors["email"] = self.error_class([_("The email address provided is not a real email.")])
```

- **Do not use `add_error("email", …)`.** Django raises `ValueError` because the form has no such field. I confirmed both behaviours in a small standalone script on Django 5.2.13, the platform's version.
- **Do not add an `email` field.** It could duplicate the field in the registration form description.
- **Keep the registration guard.** The account settings API uses the same form with data the user controls (`user_api/accounts/forms.py:121`). Without the guard, any signed-in user could use it to check addresses at your cost.

**Other files:**
- `core/settings/common.py`: add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.
- `README.md`: document the setting, the let-through behaviour, and that emails go to a third party.

### PR 2: `tutor-contrib-ilmx`
- **`tutorilmx/plugin.py`:** add the default `"EMAILABLE_API_KEY": ""`.
- **`tutorilmx/patches/openedx-lms-common-settings`** (LMS only):

```python
import os
ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
```

- **Why the environment comes first:** `k8s.py` loads the `ilmx-app-secrets` Secret as environment variables to keep keys out of `config.yml` and ConfigMaps. No settings patch reads such variables yet, so adding the key to the Secret alone would do nothing.
- **Never add the key to `MFE_CONFIG`**, which is public.
- **`README.md`:** document the setting.

## Other ways in

| Route | After this change |
|---|---|
| Google sign-up, mobile app, older registration URLs | Checked, same endpoint |
| Admin panel and bulk CSV accounts (`core/accounts.py`) | Not checked: staff-created, and they don't use this form |
| Instructor-created accounts, Django admin, management commands, dev auto-login | Not checked |
| Changing email later in account settings | Not checked |
| Live validation when leaving the email field | Not checked, on purpose: it is public and would use credits on every blur |

**Abuse:** a stranger can submit addresses to learn whether they are deliverable, or to use up credits. The existing limit of 60 sign-up attempts per IP per 7 days (`REGISTRATION_RATELIMIT`) caps this per IP. Set a usage alert at Emailable.

## Tests

| Requirement | Test |
|---|---|
| 1, 2 | Post to the v2 endpoint with a mocked `undeliverable` reply. Expect a 400, the exact text in `email[0].user_message`, and no `User`, `UserProfile`, `Registration` or `LearnerProfileExtra` rows. |
| 3 | `deliverable`, `risky`, `unknown`, missing and unrecognised states create the account. |
| 4 | Timeout, connection error, 249, 401, 402, 429, 500, non-JSON and non-object JSON all create the account. Assert the timeout is passed. |
| 5 | With an empty key, `requests` is never called and sign-up succeeds. |
| 6 | Logs contain neither key nor email. In the Tutor tests, the default is empty, the environment beats config, and the key is absent from `MFE_CONFIG` and Studio settings. |
| Guards | No call for a duplicate email, malformed email, missing status, or an account settings update containing `email`. |

- Put the feature tests in a new `tests/test_emailable.py`. Extend `tests/test_plugin.py` and `tests/test_render.py` in the Tutor plugin.
- CI requires 100% line and branch coverage in `ilmx-features-app`, and 90% in the Tutor plugin.
- By hand on staging, check the message under the email field, then correct the address and resubmit.

## Rollout
1. Confirm the privacy policy and vendor agreement allow sending learner emails to Emailable.
2. Allow outbound HTTPS from the LMS to `api.emailable.com`.
3. Merge PR 1 and rebuild the `openedx` image. Without a key it does nothing.
4. Merge PR 2 and add `ILMX_EMAILABLE_API_KEY` to the Kubernetes Secret (or Tutor config for local), then re-render the settings and restart the LMS.
5. Test on staging, then production. Watch the warning logs, because a bad key or empty credits silently lets everyone through.

**To turn it off:** clear the key everywhere it is set and restart the LMS. Existing accounts are unaffected.

## Decisions to confirm
- **Should staff-created accounts be checked?** I recommend no, because the ticket is about people signing up.
- **Is up to about 6 seconds of extra wait acceptable during an outage?** I recommend yes. Each waiting sign-up holds an LMS worker and a database transaction, so add a short "skip after failure" pause if outages prove common.
- **Which branch is `develop`?** The CI files and READMEs point to `ilmx/verawood-develop`, but these copies only have `main`. Check before branching.

## Not checked
- **Emailable's documentation:** auto mode blocked my lookup, citing your deny rules. Confirm how the key is sent (prefer a header over the URL if supported) and the "still processing" reply, which I recall as HTTP 249.
- **The running site:** I ran no project tests and did not use Tutor. The end-to-end behaviour comes from reading the code, plus the Django script above.
- **The deployed sign-up page:** I read the supplied `frontend-app-authn` copy. The Tutor plugin currently builds upstream (`AUTHN_FORK = None`), so confirm production matches.
- **Existing PRs or branches:** GitHub was unreachable. I found no mention of Emailable in the supplied code.