I investigated the code and changed nothing. I couldn't save the plan file because your permission settings block `~/.claude/**`, so this reply is the only copy. I haven't run any tests or called Emailable.

# Plan: refuse sign-ups whose email address is undeliverable

## Context
People register with addresses that cannot receive mail. The LMS should ask Emailable about the address at registration. If the answer is `undeliverable`, no account is created and the message appears under the email field. Any other answer, an Emailable outage or a missing key leaves sign-up working as it does today.

## Approach
Do the check in `IlmxProfileExtensionForm` in `ilmx-features-app`. The LMS already validates this form on every sign-up:

1. **It gets the email:** `create_account_with_params` builds the form with all submitted data (`edx-platform/openedx/core/djangoapps/user_authn/views/register.py:208`).
2. **It stops the account:** `do_create_account` merges the form's errors and raises before `user.save()` (`edx-platform/common/djangoapps/student/helpers.py:683-705`).
3. **The page already shows it:** the response is a 400 with `{"email": [{"user_message": "..."}]}`, which the sign-up page displays under the email field.

Two other places look suitable but don't work:
- **The registration filter (`core/pipeline.py`):** the LMS returns its refusals under `error_message`, not `email` (`register.py:600-605`). The sign-up page doesn't display that key, so the learner would see no message.
- **The check when the learner leaves the email field:** it doesn't block account creation, has no plugin hook, and would use Emailable credits on every check.

## Changes

### 1. `ilmx-features-app`

**New `ilmx_features_app/core/emailable.py`** with `is_undeliverable(email) -> bool`:
- With no `ILMX_EMAILABLE_API_KEY`, return `False` without making a request.
- Otherwise make one request, with no retries because a person is waiting:
  ```python
  requests.get(
      "https://api.emailable.com/v1/verify",
      params={"email": email, "timeout": 3},
      headers={"Authorization": f"Bearer {key}"},
      timeout=(2, 4),
  )
  ```
- Call `raise_for_status()`, then return `True` only when `state == "undeliverable"`. `risky`, `unknown`, a missing state or any new value lets the sign-up through.
- Catch `requests.RequestException`, `ValueError` (bad JSON) and `AttributeError` (JSON that isn't an object), log a warning and return `False`.
- Log only the exception class and HTTP status. The exception text can contain the URL with the learner's address.

**`ilmx_features_app/core/forms.py`**: add `clean()` to `IlmxProfileExtensionForm`.
- Call `super().clean()` and read `self.data.get("email")`.
- Skip the check in these cases:
  - The form already has errors, so no credit is wasted.
  - There is no email.
  - `self.instance.pk` is set, because Account settings reuses this form.
  - Django's `validate_email` rejects the address. The LMS already reports that, and our error would replace its message.
- If the address is undeliverable, set the error directly:
  ```python
  self.errors["email"] = self.error_class([_("The email address provided is not a real email.")])
  ```
- Don't use `add_error("email", ...)`: it raises `ValueError` because this form has no `email` field. Don't add that field either, because the LMS uses the form's fields to build the sign-up page.

**`ilmx_features_app/core/settings/common.py`**: add `"ILMX_EMAILABLE_API_KEY": ""` to `DEFAULTS`.

**`README.md`**: document the setting, that failures let sign-up through, and that addresses are sent to Emailable.

### 2. `tutor-contrib-ilmx`

- **`tutorilmx/plugin.py`**: add the default `"EMAILABLE_API_KEY": ""`, commented as a secret like `GOOGLE_OAUTH2_SECRET`.
- **`tutorilmx/patches/openedx-lms-common-settings`**: add the lines below. Keep the key out of the MFE settings, which are public.
  ```python
  import os
  ILMX_EMAILABLE_API_KEY = os.environ.get("ILMX_EMAILABLE_API_KEY") or {{ ILMX_EMAILABLE_API_KEY|tojson }}
  ```
  On Kubernetes, the pods already load the `ilmx-app-secrets` Secret as environment variables (`tutorilmx/k8s.py`). That keeps the key out of `config.yml` and ConfigMaps. The Tutor value is for `tutor local`.
- **`README.md`**: document the setting and both ways to supply it.

### Not changed
- **`edx-platform`**: the form is enough, so no fork is needed.
- **`frontend-app-authn`**: it already shows the error. The Tutor plugin also builds the upstream version (`AUTHN_FORK = None`), so edits here wouldn't reach the built images.
- **`ilmx-adminpanel`**: it isn't mounted here, and `ilmx-features-app` now contains the admin panel.
- **`tutor-root/config.yml`**: this is a copy without secrets, so the key must not go in it.

## Behaviour to know about
- **What is checked:** every sign-up through the registration API, including Google and mobile. Accounts created by admins, CSV upload or checkout are not checked, because `core/accounts.py` doesn't use this form.
- **General alert:** the page also shows its usual alert above the form, as it does for any field error.
- **Embedded sign-up pages (`?host=`):** server errors appear under the field only at the next submit. Duplicate emails already behave this way, and changing it would need an authn fork.
- **Delay:** if Emailable is slow, sign-up normally waits about 6 seconds at most, then continues. The call runs inside the account transaction but before any write, so it holds no row locks.
- **Credits:** a sign-up refused for a reason this form can't see, such as a weak password, still uses a credit.

## Tests

**`ilmx-features-app`** (CI requires 100% line and branch coverage)
- New `tests/test_emailable.py`, mocking `requests.get`:
  - No key means no request.
  - Each `state` value gives the right result.
  - Timeout, connection error, 402/429/500, a 249 "try again" answer, bad JSON and non-object JSON all return `False`.
  - The key is in the header and not the URL, and neither the key nor the address is logged.
- `tests/test_core.py`: each skip case, the `email` error, and no `email` in `form.fields`.
- Requests to the `user_api_registration_v2` endpoint:

| Case | Expected |
|---|---|
| Undeliverable | 400, exact message under `email`, no `User` row |
| Deliverable | 200, account created |
| Emailable times out | 200, account created |
| No key | 200, no request sent |

**`tutor-contrib-ilmx`**
- `tests/test_plugin.py`: add the key to `test_secrets_and_ids_default_empty`.
- `tests/test_render.py`: the key is empty by default, the Tutor value is used, the environment variable wins, and the key is absent from Studio and MFE settings.

## Verification and rollout
1. Run `make coverage` in `ilmx-features-app` and `pytest -q tests` in `tutor-contrib-ilmx`.
2. Make one manual call with a real key to confirm the Bearer header, the `timeout` parameter and the response format. Those details come from my knowledge of the API, not this workspace. If Bearer is refused, send the key as the `api_key` parameter.
3. Test in `tutor dev`:
   - Without a key, registration works as before.
   - With a key, an undeliverable address shows the message and creates no user. Correcting the address then works.
   - With `api.emailable.com` blocked in the LMS container, sign-up still works.
4. Merge `ilmx-features-app`, rebuild the `openedx` image and deploy it with the `tutor-contrib-ilmx` change. There is no migration or MFE rebuild.
5. Add the key last, then restart the LMS. Removing the key and restarting turns the check off.
   - **Kubernetes:** add it in AWS Secrets Manager so it reaches `ilmx-app-secrets`.
   - **`tutor local`:** run `tutor config save --set ILMX_EMAILABLE_API_KEY=...`.
6. Set an alert on the new warnings, because an expired key or used-up credits would let every address through. Also confirm that your privacy policy covers sending addresses to Emailable.
