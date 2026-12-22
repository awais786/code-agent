The plan below is complete, but I couldn't save it to the plan file: your permission settings deny access to `~/.claude/**`. No code was changed.

# Plan: refuse sign-ups with undeliverable email addresses

## Context
When someone registers, the LMS asks Emailable about the address. If `state` is `undeliverable`, no account is created and the message appears under the email field. Any problem with Emailable lets the sign-up through, and with no API key there is no check.

## Approach
Put the check in the registration extension form that `ilmx-features-app` already owns. Supply the key from `tutor-contrib-ilmx`. `edx-platform` and `frontend-app-authn` don't change.

**Why the form works**
- The registration view builds this form with everything submitted, including `email` (`edx-platform/openedx/core/djangoapps/user_authn/views/register.py:208`).
- `do_create_account` raises the form's errors before it saves the user (`edx-platform/common/djangoapps/student/helpers.py:683`).
- The response is a 400 with `{"email": [{"user_message": "…"}]}`. The sign-up page already shows that under the email field.

**Why not elsewhere**

| Option | Problem |
|---|---|
| `StudentRegistrationRequested` filter | The view returns its message as `error_message`, not `email`, so the learner would only see the generic alert. |
| `edx-platform` | The project does not fork it, and images are built from the upstream branch. |
| `frontend-app-authn` | No change is needed. `AUTHN_FORK` is `None`, so a change there would not reach the built images. |
| Validation endpoint (runs when leaving the field) | It can be bypassed, and it would spend Emailable credits each time. |

## Changes

### 1. `ilmx-features-app`

**New file `ilmx_features_app/core/emailable.py`**, with `is_undeliverable(email) -> bool`:
- **No key:** return `False` without making a request.
- **Request:** one `requests.get` to `https://api.emailable.com/v1/verify`, with `params={"email": email}`, an `Authorization: Bearer <key>` header and `timeout=settings.ILMX_EMAILABLE_TIMEOUT`. The header keeps the key out of URLs. Don't retry.
- **Result:** return `True` only when the JSON is a dict with `state == "undeliverable"`.
- **Everything else returns `False`:** other states, a missing `state`, timeouts, connection errors, 4xx/5xx and invalid JSON.
- **Logging:** log a warning with only the exception class and HTTP status. The exception text contains the URL, and so the learner's address.

**`ilmx_features_app/core/forms.py`**: add this to `IlmxProfileExtensionForm`:

```python
def clean(self):
    cleaned_data = super().clean()
    email = str(self.data.get("email") or "").strip()
    if email and not self.errors and _well_formed(email) and is_undeliverable(email):
        # `email` belongs to upstream's form; add_error() rejects names that are not fields here.
        self._errors["email"] = self.error_class([EMAIL_NOT_REAL])
    return cleaned_data
```

- `EMAIL_NOT_REAL` is `_("The email address provided is not a real email.")`.
- `_well_formed` wraps Django's `validate_email`. Malformed addresses keep the existing message and cost no credit.
- Don't declare an `email` field on this form, because upstream adds its fields to the sign-up form description.
- The account settings API also uses this form, but normally sends no `email`, so nothing is checked there.

**`ilmx_features_app/core/settings/common.py`**: add `"ILMX_EMAILABLE_API_KEY": ""` and `"ILMX_EMAILABLE_TIMEOUT": 5` to `DEFAULTS`.

**`README.md`**: document the two settings and the check.

### 2. `tutor-contrib-ilmx`

**`tutorilmx/plugin.py`**: add the default `"EMAILABLE_API_KEY": ""`, with the same "secret, never the repo" comment as the Google secret.

**`tutorilmx/patches/openedx-lms-common-settings`** (LMS only):

```python
import os
ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
```

- On Kubernetes, pods already receive the `ilmx-app-secrets` Secret as environment variables (`tutorilmx/k8s.py`), but none of the plugin's settings patches read them. Reading the variable keeps the key out of Tutor's config and ConfigMaps.
- Local and dev setups use the Tutor value.
- Never add the key to `MFE_CONFIG`, which is public.

**`README.md`**: document the setting and both ways to set it.

## Tests

**`ilmx-features-app`** (CI requires 100% line and branch coverage)
- **New `tests/test_emailable.py`**, with `requests.get` mocked:
  - each `state`, and no key (no request made)
  - timeout, connection error, 401/402/429/500, a 249 "try again" reply, invalid JSON and non-dict JSON
  - the logs contain neither the key nor the address
- **Form tests in `tests/test_core.py`:**
  - an undeliverable address gives the exact message on `email`
  - no request for a malformed or missing email, or an invalid `status`
  - `email` is not in `form.fields`
- **Endpoint tests against `/api/user/v2/account/registration/`:**
  - undeliverable returns 400 with the message under `email` and creates no `User`
  - deliverable, timeout and no key each return 200 and create an account

**`tutor-contrib-ilmx`**
- Add the key to `test_secrets_and_ids_default_empty`.
- In `tests/test_render.py`, check that the Tutor value is rendered and that the environment variable wins.
- Also check that the key is absent from `MFE_CONFIG` and the Studio settings.

## Verification
1. Run `make test` and `make coverage` in `ilmx-features-app`, `pytest -q tests` in `tutor-contrib-ilmx`, and the pre-commit hooks.
2. In dev without a key, sign-up works as before and no request goes out.
3. In dev with a key (`tutor config save --set ILMX_EMAILABLE_API_KEY=…`, then restart the LMS), an undeliverable address shows the message and creates no user. A real address registers.
4. With a wrong key, sign-up still works and a warning is logged.

## Rollout
1. Release `ilmx-features-app`; it does nothing without a key.
2. Release `tutor-contrib-ilmx`, then rebuild and deploy the openedx image.
3. Add `ILMX_EMAILABLE_API_KEY` to the AWS secret behind `ilmx-app-secrets`, and restart the LMS pods.

To turn the check off, remove the key and restart the LMS.

## Things to know
- **Google sign-ups are checked too.** They use the same endpoint, and the form lets the learner edit the address.
- **Accounts created by staff are not checked.** The admin panel, bulk CSV and checkout go through `core/accounts.py`, which doesn't use this form.
- **A slow Emailable delays sign-up by about 5 seconds.** The wait happens inside the registration transaction, but before any account row is written.
- **The generic alert also appears.** After a refusal, the page shows its usual "Please check your responses and try again." at the top as well.
- **Learner addresses go to a third party.** Check your privacy policy before enabling this.
- **Two API details are unconfirmed.** I relied on my own knowledge for Bearer authentication and the 249 status, and did not check either against the live API or its docs. Step 3 of the verification tests the first; if it fails, send the key as the `api_key` parameter instead.
- **A rejected key lets everyone through.** Set up monitoring for the warning, because sign-up will look normal.
