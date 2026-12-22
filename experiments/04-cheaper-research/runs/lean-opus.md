# Plan for Issue 18: refuse sign-up when Emailable says the address is undeliverable

I read the code only: nothing was changed and no tests were run. Risk is **high** because this touches registration, sends learner data to a third party and adds a secret, so the plan needs your approval before any code is written.

## Recommendation
- **`ilmx-features-app`:** add the check here. It runs just before a new user row is saved, and only for the public registration view.
- **`tutor-contrib-ilmx`:** pass the API key to the LMS here.
- **`edx-platform` and `frontend-app-authn`:** no change. The sign-up page can already show a server error under the email field.

## How sign-up works today
Paths in this section are under `edx-platform/`, except the sign-up page ones.

1. **The registration filter is the wrong place.** `RegistrationView.post` runs it before the duplicate and form checks. Its refusal always comes back as `error_message`, never `email`, so the text would not appear under the field (`openedx/core/djangoapps/user_authn/views/register.py:596-605`).
2. **Saving the user is the right place.** `do_create_account` raises all form errors first, then calls `user.save()` (`common/djangoapps/student/helpers.py:683-705`).
3. **The platform already refuses accounts at that point.** Its `pre_save` receiver raises `AccountValidationError(field="email")` for retired emails (`common/djangoapps/student/signals/receivers.py:38-66`).
4. **That error has the right shape.** The view returns a 409 with `{"email": [{"user_message": "…"}], "error_code": "…"}` (`register.py:695-699`).
5. **The sign-up page puts it under the field.** It accepts 409, maps each key to its field, and passes `errors.email` to the email input (`frontend-app-authn/src/register/data/apiHook.ts:49-54`, `components/RegisterContext.tsx:141-152`, `RegistrationPage.jsx:351-361`).

The page also shows its usual banner at the top, "Please check your responses and try again", as it does for other server-side field errors.

## Changes

### 1. `ilmx-features-app`

**New `ilmx_features_app/core/email_verification.py`**
- `is_undeliverable(email)` returns `True` only for HTTP 200 with a JSON object whose `state` is `"undeliverable"`.
    - With no key it returns `False` without making a call.
    - Timeouts, connection errors, any other status (including 249, 402 and 429), bad JSON and unknown states all return `False`, so sign-up continues.
    - It makes one attempt with no retries, using `timeout=(2, 5)` for connect and read.
    - It logs a warning with only the exception class or status code. It never logs the address, URL, key or exception text, because `requests` errors can include the URL. Do not copy `core/mixpanel.py`, which logs the exception.
- `reject_undeliverable_email(sender, instance, raw, **kwargs)` is the `pre_save` receiver. It acts only if the user is new, `raw` is false, and the current request (from `crum`) resolves to `RegistrationView`. It then raises:

  ```python
  AccountValidationError(
      "The email address provided is not a real email.",
      field="email",
      error_code="undeliverable-email",
  )
  ```

  Keep the `error_code`: without it, the auto-submitted Google sign-up form keeps showing its spinner (`RegistrationPage.jsx:321`).

**Existing files**
- `core/apps.py`: connect the receiver in `ready()`, for the LMS only, with a `dispatch_uid`.
- `core/settings/common.py`: add `ILMX_EMAILABLE_API_KEY: ""` to `DEFAULTS`.
- `README.md`: add the setting and describe the check.

### 2. `tutor-contrib-ilmx`
- **`tutorilmx/plugin.py`:** add the default `"EMAILABLE_API_KEY": ""`, with a comment that the value never goes in the repo.
- **`tutorilmx/patches/openedx-lms-common-settings`:**

  ```python
  import os
  ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
  ```

  The environment comes first because `k8s.py:10-12` says API keys arrive from AWS Secrets Manager as environment variables and must stay out of `config.yml`. No settings patch reads them yet, so this line is needed. Local setups can use the Tutor value.
- **Do not add the key to `mfe-lms-common-settings`.** `MFE_CONFIG` is sent to browsers.
- **`README.md`:** explain how to set the key.

## Options rejected

| Option | Why not |
|---|---|
| Registration filter | The message shows in the wrong place, and invalid or duplicate forms would use API credits |
| Live validation endpoint | It runs on every email blur, so strangers could spend credits, and it does not block direct API posts |
| Registration extension form | It cannot tell whether the main form is valid |
| Forking the platform or sign-up page | Not needed |

The main cost of this design is that the call happens inside the open registration transaction. It is before the first account write, but it holds a worker and a database connection for up to about 7 seconds in a typical worst case.

## Other ways to create or change an account

| Route | Result |
|---|---|
| Sign-up page, all five registration URLs, direct API posts | Checked |
| Google sign-up, web or mobile | Checked, because it uses the same view |
| Invalid form, duplicate email or username | Refused earlier, no API call |
| Admin panel and bulk creation (`core/accounts.py`), instructor CSV, LTI, management commands, test auto-auth | Not checked; the ticket covers people registering |
| Changing email later in account settings | Not checked; suggest a follow-up ticket |

**Abuse:** the existing limit of 60 registration posts per IP per 7 days runs first (`REGISTRATION_RATELIMIT`). An attacker with many IPs could still use up credits, after which sign-up continues unchecked. I would add an Emailable usage alert, not a custom cap or cache.

## Tests
CI for `ilmx-features-app` requires 100% line and branch coverage. Mock `requests` in every test, so no real calls are made.

**New `ilmx-features-app/tests/test_email_verification.py`**, posting to `user_api_registration`:

| Requirement | Test |
|---|---|
| Undeliverable is refused | 409, with no `User`, `UserProfile` or `Registration` row |
| Message is on the field | Exact text at `email[0].user_message`, plus the `error_code` |
| Other states are allowed | `deliverable`, `risky`, `unknown`, missing or unexpected: account created |
| Emailable down or slow | Timeout, connection error, 249, 402, 429, 500, bad JSON, non-object JSON: account created, and the timeout is passed |
| No key | Account created, no HTTP call |
| Key and email stay private | Neither appears in logs, even when the exception text contains them |
| No wasted calls | None for a duplicate email, bad password, validation endpoint, admin creation, or saving an existing user |

Start with an ordinary `TestCase`, as the platform's own registration filter tests do. The test settings allow only 5 registrations a minute, so clear the cache between cases.

**`tutor-contrib-ilmx`**
- `tests/test_plugin.py`: the key defaults to empty.
- `tests/test_render.py`: cover the Tutor value, the environment value winning, both empty, and the key being absent from the MFE patch.

**By hand, in a browser:** with a mocked `undeliverable` reply, confirm the text appears under the email field, then clears when the address is corrected. Also check Google sign-up.

## Rollout
1. Open one PR per repository, each branched from `develop` and targeting `develop`. Merge order does not matter, because the check stays off without a key.
2. Rebuild and deploy the openedx image. There are no migrations and no sign-up page rebuild.
3. Add `ILMX_EMAILABLE_API_KEY` to the secret behind `ilmx-app-secrets`, or set it with `tutor config save --set` outside Kubernetes. Then redeploy or restart the LMS.
4. Try it on staging first. Watch the warnings, especially 401, 402 and timeouts, because those mean sign-ups are going through unchecked.

To turn it off, remove the key everywhere it is set and restart the LMS. Existing accounts are not affected.

## To confirm before coding
- **Emailable's API details:** I could not open their documentation. Check whether the key can go in an `Authorization` header (preferred, as it keeps the key out of URLs), whether there is a server-side timeout option, and what 249 means.
- **Response time:** if Emailable often takes more than 5 seconds, many bad addresses will get through. Measure this on staging.
- **Privacy:** learner emails will go to a third party. The site owner should approve this and check the privacy policy.
- **Branch name:** the ticket says `develop`, but CI and the README mention `ilmx/verawood-develop` and `ilmx/verawood-main`. These copies contain only `main`, so I could not check that `develop` exists.

## Not checked
- Git history, open PRs and existing work: the copies are single snapshots and GitHub is unreachable.
- The production secret setup and `tutor-root/config.yml` values beyond the release, plugins and mounts.