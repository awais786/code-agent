I've written the plan, but only in this reply. Your `~/.claude/**` deny rule blocked saving it to the plan file. No code was changed and nothing was run.

# Plan: refuse sign-ups with undeliverable email addresses

## Context

People register with addresses that cannot receive mail. At registration, the LMS should ask Emailable about the address and refuse it only when the answer is `undeliverable`. Any Emailable problem, or no API key, leaves sign-up as it is today.

## Approach

Do the check in the site's existing registration extension form, `IlmxProfileExtensionForm` in `ilmx-features-app`. Pass the key through `tutor-contrib-ilmx`. `edx-platform` and `frontend-app-authn` stay unchanged.

**Why the form works**
- `create_account_with_params` (`edx-platform/openedx/core/djangoapps/user_authn/views/register.py:117`) passes all submitted values, including `email`, to the form named by `PROFILE_EXTENSION_FORM`.
- `do_create_account` (`edx-platform/common/djangoapps/student/helpers.py:683`) merges that form's errors with its own and raises before saving a user.
- The view then returns a 400 with the message under `email`. The sign-up page already shows such errors under the email field.

**Why not the registration filter** (`core/pipeline.py`, where the default country is set)
- The view returns a filter's refusal under `error_message`, not `email`, so the learner would see only the generic banner.
- Fixing that needs a fork of the sign-up page. `AUTHN_FORK` is `None` in the Tutor plugin, so images ship the upstream version.

## Changes

### 1. `ilmx-features-app`

**`ilmx_features_app/core/emailable.py` (new)**, with `is_undeliverable(email) -> bool`:
- **Skip:** return `False` without a request if `ILMX_EMAILABLE_API_KEY` is empty or Django's `validate_email` rejects the address. Upstream already reports bad formats.
- **Request:** `requests.get("https://api.emailable.com/v1/verify", params={"email": email}, headers={"Authorization": f"Bearer {key}"}, timeout=5)`, then `raise_for_status()`.
- **Result:** `True` only if `state == "undeliverable"`.
- **Failure:** catch `requests.RequestException`, `ValueError` and `AttributeError` (timeouts, 4xx/5xx, unexpected JSON), log a warning and return `False`.
- **Logging:** log only the exception class and HTTP status. The exception text can contain the URL, and so the learner's address. The status shows when a bad key or used-up credits have silently stopped the check.

**`ilmx_features_app/core/forms.py`**, added to `IlmxProfileExtensionForm`:

```python
def __init__(self, *args, **kwargs):
    super().__init__(*args, **kwargs)
    # Only on submitted data: a declared field would also be added to the sign-up form description.
    if self.is_bound and "email" in self.data:
        self.fields["email"] = forms.CharField(required=False)

def clean_email(self):
    email = self.cleaned_data["email"]
    if is_undeliverable(email):
        raise forms.ValidationError(_("The email address provided is not a real email."))
    return email
```

- `Meta.fields` stays `("status",)`, so the address is not stored in `LearnerProfileExtra`.
- It is a `CharField` because this form's `email` error replaces upstream's, so it must not add its own format error.

**`ilmx_features_app/core/settings/common.py`**: add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.

**`README.md`**: document the setting and the check.

### 2. `tutor-contrib-ilmx`

- **`tutorilmx/plugin.py`**: add the default `"EMAILABLE_API_KEY": ""` next to `GOOGLE_OAUTH2_SECRET`, which is handled the same way.
- **`tutorilmx/patches/openedx-lms-common-settings`**: add the lines below. This patch reaches only the LMS. Never put the key in `mfe-lms-common-settings`, because the MFE config is public.

  ```python
  import os
  ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
  ```

  The environment variable is for Kubernetes. `tutorilmx/k8s.py` loads the Secret `ilmx-app-secrets` into the pods so that keys stay out of `config.yml` and ConfigMaps. No setting in this plugin reads those variables yet.
- **`README.md`**: document the setting and both ways to supply the key.

### 3. Deployment

- **All environments:** rebuild the `openedx` image. There is no migration and no MFE rebuild.
- **Kubernetes:** add `ILMX_EMAILABLE_API_KEY` to the AWS Secrets Manager entry behind `ilmx-app-secrets`, then restart the LMS.
- **`tutor local`:** run `tutor config save --set ILMX_EMAILABLE_API_KEY=...`, then restart the LMS.
- **Development:** nothing to set. `tutor-root/config.yml` does not change.

## Behaviour to know

- **Covered:** every self-registration endpoint, including Google sign-up.
- **Not covered:** accounts created by admins (panel or CSV), which do not use this form, and later email changes.
- **Timing:** the check runs on submit, not when the learner leaves the field. The on-blur endpoint has no extension point, and it would mean more Emailable calls.
- **Slow Emailable:** sign-up normally waits about 5 seconds, then continues. The wait happens inside the registration transaction but before any write.
- **Privacy:** learners' addresses go to a third party, so check that the privacy policy covers it.
- **To confirm first:** check Emailable's docs for the Bearer header, which I could not test here. If only an `api_key` query parameter works, the logging rule above also keeps the key out of the logs.

## Verification

**`ilmx-features-app`** (`make test`, `make coverage`; CI requires 100% line and branch coverage):
- **`tests/test_emailable.py` (new)**, with `requests.get` mocked:
  - Only `undeliverable` returns `True`; `deliverable`, `risky`, `unknown` and a missing state return `False`.
  - Timeout, connection error, 401, 402, 429, 500 and bad JSON return `False`.
  - No key or a malformed address makes no request.
  - Logs contain neither the address nor the key.
- **`tests/test_core.py`**:
  - There is no `email` field on an unbound form or when the data has no `email`.
  - The error lands on `email`, and saving still works.
- **Through the real endpoint**, `/api/user/v2/account/registration/`:
  - Undeliverable gives a 400 with the exact message under `email`, and no `User` is created.
  - A timeout gives a 200 and creates the user.
  - No key gives a 200 and makes no request.
  - The form description lists `email` once.

**`tutor-contrib-ilmx`** (`pytest -q tests`):
- Add the key to `test_secrets_and_ids_default_empty`.
- In `test_render.py`, check that the Tutor value renders, the environment variable wins, and the default is empty.
- Also check that the key is absent from the Studio settings and the MFE config.

**By hand** (`tutor dev`):
1. Without a key, sign-up works as before.
2. With a key and an undeliverable address, the message appears under the email field and no user exists. Correcting the address clears the message, and sign-up works.
3. With `api.emailable.com` unreachable from the LMS container, sign-up works and a warning is logged.
