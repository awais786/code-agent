# Plan for issue 18: refuse sign-ups with undeliverable email addresses

This is a plan only: I changed no code and ran no tests. **Risk is high**, because it touches registration, sends learner emails to a third party and adds a secret. Someone should approve the design before coding starts.

## Current behaviour
- Sign-up checks an email's format, allowed patterns and duplicates, but never whether it can receive mail (`edx-platform/.../user_authn/views/registration_form.py:266`).
- All sign-ups, including Google/SSO, go through `RegistrationView.post`. It calls `create_account_with_params`, then `do_create_account`, which raises any form errors before `user.save()` (`common/djangoapps/student/helpers.py:683-705`).
- A `ValidationError({"email": [...]})` raised there becomes a 400 with `{"email": [{"user_message": ...}]}` (`register.py:700-712`). The sign-up page already shows that under the email field (`RegisterContext.tsx:141-152`, `RegistrationPage.jsx:174-182`).

So neither `edx-platform` nor `frontend-app-authn` needs a change.

## Design
**Recommended:** a `pre_save` receiver on `User` in `ilmx-features-app`, active only for new users created by `RegistrationView`. It runs after all form validation and before the insert, so invalid forms cost no Emailable credit and a refusal writes nothing.

| Rejected option | Why |
|---|---|
| `StudentRegistrationRequested` filter (the usual hook) | Its refusal is returned as `error_message`, not `email` (`register.py:596-605`). The learner would see only a generic banner. It also runs before validation. |
| `save()` of our registration extension form | It runs after the user insert. The rollback removes the row, but a tracking event with the refused email has already been sent (`student/models/user.py:817`). The profile-edit API uses the same form. |
| Patching or forking the platform or sign-up page | Not needed, and the plugin's README keeps start-up patches to one. |

## Changes

### 1. `ilmx-features-app` (the behaviour)
- **New `ilmx_features_app/core/emailable.py`**
  - `is_undeliverable(email)`:
    - Returns `False` with no HTTP call when there is no key.
    - Otherwise calls Emailable with `timeout=(2, 5)`.
    - Returns `True` only for HTTP 200, a JSON object and `state == "undeliverable"`.
    - Everything else allows the sign-up: timeouts, connection errors, other statuses (including 249, 402 and 429) and bad JSON.
    - Logs only the status or exception class. Never log the exception text, because the URL can contain the key and email.
  - `on_user_pre_save(...)`:
    - Acts only if `instance._state.adding`, `raw` is false, and the current request (via `crum`) resolved to `RegistrationView`.
    - Compares the **view class, not URL names**. Five URLs reach this view, including the old `create_account` (`urls_common.py:22-39`).
    - Raises `ValidationError({"email": [_("The email address provided is not a real email.")]})`.
- **`core/apps.py`:** connect the receiver in `ready()` with a `dispatch_uid`, for both LMS and Studio. Studio also serves the registration URLs (`cms/urls.py:51`), so an LMS-only check could be bypassed.
- **`core/settings/common.py`:** add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.
- **`README.md`:** document the setting and the behaviour.

### 2. `tutor-contrib-ilmx` (the secret)
- **`tutorilmx/plugin.py`:** default `"EMAILABLE_API_KEY": ""`, next to the Google secret.
- **`patches/openedx-common-settings`** (shared by LMS and Studio):
  ```python
  import os
  ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
  ```
  The environment variable comes first because on Kubernetes, API keys are meant to come from the `ilmx-app-secrets` Secret and never from `config.yml` or ConfigMaps (`tutorilmx/k8s.py:10-12`).
- **Never** add the key to `mfe-lms-common-settings`, which is public.
- **`README.md`:** document the setting.

## Other ways to create an account or change an email

| Route | Checked? |
|---|---|
| Sign-up page, mobile, old URLs, Studio host | Yes |
| Google/SSO sign-up, including auto-submit | Yes. On refusal the form replaces the spinner and shows the error. |
| Admin panel (single and bulk), instructor bulk enrolment, LTI, Django admin, commands | No: not self-registration |
| Changing email on an existing account | No: outside this ticket. A follow-up could cover it. |
| Email check when leaving the field | No. It creates no account, and checking there would spend credits on an anonymous endpoint. |

**Abuse:** anonymous users can spend credits or test addresses, limited by the existing 60 sign-up POSTs per 7 days per IP (`openedx/envs/common.py:856`).

## Tests

**`ilmx-features-app/tests/test_emailable.py`** (CI requires 100% coverage), posting to the real registration endpoint with `requests.get` mocked:

| Requirement | Test |
|---|---|
| Undeliverable is refused | 400, exact text under `email`, no `User` row, no tracking event. Repeat on the `create_account` URL. |
| Other states pass | `deliverable`, `risky`, `unknown` and a missing state create the account |
| Emailable down or slow | Timeout, connection error, 249, 402, 429, 500, bad JSON and a non-object body all create the account. Logs contain neither key nor email. |
| No key | Account created, `requests.get` never called |
| No wasted calls | None for an invalid form, duplicate email, admin-panel creation or saving an existing user |
| Studio | The receiver is connected and works under `cms.envs.test`. CI only runs LMS settings, so run this separately. |

**`tutor-contrib-ilmx/tests`** (90% coverage gate):
- Add the key to `test_secrets_and_ids_default_empty`.
- Check that it renders from config, that the environment variable wins, and that it never appears in the MFE settings.

**By hand on a dev stack:** the message appears under the email field, for both a normal and a Google sign-up.

## Rollout
1. Branch each repository from `develop` and open one PR into `develop` per repository. Merge `ilmx-features-app` first; without a key it does nothing.
2. Rebuild the `openedx` image and redeploy LMS and Studio. No migration or MFE rebuild is needed.
3. Add `ILMX_EMAILABLE_API_KEY` to the Kubernetes secret, or use `tutor config save --set` elsewhere. Then restart LMS and Studio.
4. Watch the warning logs and credit balance. **If credits run out, sign-ups continue unchecked.**

To switch it off, remove the key and restart. Existing accounts are unaffected.

## Decisions to confirm
1. **Privacy:** is sending learner emails to Emailable covered by your privacy policy and a data agreement? Settle this before setting a production key.
2. **Generic banner:** the page also shows "We couldn't create your account. Please check your responses and try again." at the top, as for any refused sign-up. I recommend accepting it, since removing it means forking the sign-up page.
3. **Wait time:** a slow Emailable adds roughly 5–7 seconds before sign-up continues, with a database transaction open. I recommend accepting this; a shorter limit would let more bad addresses through.

## Not checked
- **Emailable's API details:** auto mode blocked my attempt to fetch its public docs. The 249 "still processing" status is from memory. Confirm it, the parameter names and whether the key can go in an `Authorization` header, which is safer than the URL.
- **The `develop` branches:** these copies are snapshots without one. CI refers to `ilmx/verawood-develop` for a sibling repository, so confirm the name.
- **The live site:** its configuration, rate-limit overrides and deployed sign-up page version. The plan assumes the stock page in this workspace.
- **Existing work:** I couldn't look for an open PR or branch. There is no Emailable code in the plugin files I read.