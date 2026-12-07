# Registration usability correction — 07.12.2026

Registration previously created an inactive account and simulated activation email in the admin outbox, then redirected to login without explaining the missing activation. The account existed in Railway PostgreSQL but could not log in until activated.

The login screen now explains the required step and links to the registering session's own simulated email. A correct password for an inactive account restores that session context; an expired link can be renewed by a CSRF-protected POST. Anonymous or unrelated sessions cannot access it. Activation still requires its separate one-use confirmation; active user/admin authorization is unchanged. This demonstrates activation but **does not verify ownership of a real email address or send email**.

Version W3-defense-3. Two added automated regression tests cover session isolation, login before/after activation, token replay, expired-link renewal, password requirement and CSRF. Actual run and public deployment results are recorded separately after execution. Previous W1–W3 materials dated06.12 describe the earlier deployment and remain historical evidence.

Demo account credentials are delivered privately in chat; no account passwords, activation tokens or connection strings belong in source, screenshots or reports.

## Executed verification

- Local PostgreSQL: **61/61 passed**, 103.913 seconds; full log in `evidence/registration_fix_2026-12-07/local_61_tests.log`.
- Railway deployment `c85a618d-177b-4721-8041-e8659eb63f64`: SUCCESS; published application commit `c2a47bb85fe3581d742d1583cbd952f4c8723b8d`, W3-defense-3.
- Public Edge/Playwright plus read-only PostgreSQL assertions: **20 checks passed**, 07.12.2026 20:37:55 Europe/Bratislava. Includes the reported account recovery, a prepared ordinary demo account, a separate fresh registration, persisted inactive user/vehicle/activation, unrelated-session rejection, pre-activation login refusal, successful activation/login, replay and duplicate rejection, server-side invalid-field rejection, user/admin separation, and availability of five authenticated pages.
- Exact machine-readable evidence: `evidence/registration_fix_2026-12-07/live_verification.json`; two new original PNG show the prepared synthetic demo profile and the registration activation instructions. Neither includes passwords or activation token URLs.
- The newly reported account's password was not changed; its activation was confirmed through the published application. No old database was reset, no unrelated Railway service was redeployed, and no schema migration was necessary.
- A new GitHub Actions run was not identified by the connector during this check; new CI completion is **not claimed**. The local61-test run and live20 checks were actually executed. These checks do not claim that every parking UC variant was manually repeated today.
