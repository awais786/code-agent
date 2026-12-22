This workspace holds the code of one Open edX site that runs with Tutor.

We need this:

People sign up with email addresses that cannot receive mail. When someone registers, check the address with the
Emailable API (https://api.emailable.com/v1/verify, which returns a `state` such as deliverable, risky, undeliverable or
unknown). If it is undeliverable, refuse the registration: no account is created, and the learner sees "The email address
provided is not a real email." under the email field of the sign-up page. If Emailable is down or slow, sign-up must still
work. The API key is a secret, and development setups without a key must work as before.

Investigate the code and write an implementation plan. Say what you would change, in which repository and files, and why
there. Do not change any code. Finish with the complete plan as your reply; do not ask questions.
