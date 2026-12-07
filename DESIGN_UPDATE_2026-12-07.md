# W3-defense-4 — interface and non-disruptive live occupancy

## Changes

- Shared responsive visual system: navy/teal palette, unified forms/tables/buttons, account identity, active navigation tabs, keyboard focus and skip link. Local assets only; no external font/CDN dependency.
- Reservation: vehicle/tariff and time sections, native date/time pickers, today/tomorrow and duration shortcuts, selected-interval summary and explicit Bratislava timezone. Final price/time validation remains server-side; the duration preview is approximate across clock changes.
- Booking drafts are scoped by account and current browser tab in sessionStorage. Only date/time and vehicle/tariff IDs are saved; no passwords, CSRF or payment tokens. Explicit URL parameters and server-rejected POST values take precedence. Logout clears these drafts.
- Occupancy: state counters, labelled garage plan, floor/entrance/distance, physical-state legend, expandable sensor details, independent future interval form, selected interval transferred to reservation.
- Removed the five-second page-level meta refresh from occupancy. Only its physical-state HTML fragment refreshes via a no-store GET endpoint. Reservation has no polling or page reload. Input values, focus and expanded sensor details survive refresh; network failure is explicitly labelled as a last-loaded, unverified current state.
- No schema changes or migration needed; payment, credit, capacity, authentication, assignment and sensor rules retain their existing implementation. The scheduler still never invents a physical signal.

## Verification

Final local PostgreSQL regression run: **63/63 passed in50.680 seconds**, no skips; full log in `evidence/design_2026-12-07/local_63_tests.log`. New regressions cover form-free fragment/no-store/stale-state behavior and exact retention of rejected booking inputs. The existing physical percentage display retained its two decimal places. An existing history-test fixture now uses the Bratislava calendar date required by the actual date filter, rather than a UTC day that differs near midnight.

Browser checks use real Edge/Playwright at1440px and390px, two separate11.2-second waits, document identity and exact input/focus assertions, navigation/reload draft restoration, time shortcuts, immediate mode, invalid interval, future-to-booking transfer, simulated network failure/recovery, and eight mobile pages. Results and original desktop/mobile screenshots are in the same evidence directory, separately labelled LOCAL or Railway. Public verification is recorded only after the actual deployment.

This changes the current app interface; the PDF evidence ZIP dated06.12 remains historical and does not contain this newer design. Existing external-system simulations and previously documented incomplete requirements are not resolved by a visual redesign.

## Published verification

Railway deployment `de157ee6-9df5-4022-9356-9d1ba5a025af`: SUCCESS. `/healthz` returned W3-defense-4, application commit `0f8c0e74bbf6e5d68263c1dd9242e951072299bf`. Live verification completed07.12.2026 at22:15:53 Europe/Bratislava: **25/25 browser checks passed**, zero JavaScript errors. The same25 checks also passed locally after restarting the local server with the final templates. The two11.2-second waits were actually performed on the public website; exact input values, focused control and document identity survived.

Original screenshots: `Railway_booking_desktop.png`, `Railway_booking_mobile.png`, `Railway_occupancy_desktop.png`, `Railway_occupancy_mobile.png`; full machine-readable checks: `Railway_browser_checks.json`. Synthetic demo account only; no passwords or tokens appear in these screenshots. Browser verification submitted only an invalid booking interval, with no payment/credit/sensor mutation. New GitHub CI completion is not claimed by this report; the executed full regression result is the local63-test run.
