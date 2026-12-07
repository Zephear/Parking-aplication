# Registration usability correction — 07.12.2026

Registration previously created an inactive account and simulated activation email in the admin outbox, then redirected to login without explaining the missing activation. The account existed in Railway PostgreSQL but could not log in until activated.

The login screen now explains the required step and links to the registering session's own simulated email. A correct password for an inactive account restores that session context; an expired link can be renewed by a CSRF-protected POST. Anonymous or unrelated sessions cannot access it. Activation still requires its separate one-use confirmation; active user/admin authorization is unchanged. This demonstrates activation but **does not verify ownership of a real email address or send email**.

Version W3-defense-3. Two added automated regression tests cover session isolation, login before/after activation, token replay, expired-link renewal, password requirement and CSRF. Actual run and public deployment results are recorded separately after execution. Previous W1–W3 materials dated06.12 describe the earlier deployment and remain historical evidence.

Demo account credentials are delivered privately in chat; no account passwords, activation tokens or connection strings belong in source, screenshots or reports.
