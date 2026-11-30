# Booking-system playbooks

The `playbook` on each `inventory.yaml` source points here. Read that file before
using the source. A playbook describes a conservative browser workflow; it is
not permission from the platform to automate. The owner remains responsible for
their account, contract, customer notices, and platform terms.

## Available playbooks

| System | File | Default write posture |
| --- | --- | --- |
| Airリザーブ (AirRESERVE) | [airreserve.md](airreserve.md) | Recruit authorization and owner approval |
| STORES 予約 | [stores-reservation.md](stores-reservation.md) | Owner approval, then submit |
| Hot Pepper Beauty / SALON BOARD | [salon-board.md](salon-board.md) | Handoff without Recruit authorization |
| RESERVA | [reserva.md](reserva.md) | **No browser automation without written platform permission** |
| Google Calendar appointment schedules | [google-calendar.md](google-calendar.md) | Owner approval, then booking page or configured calendar method |
| Unknown booking website | [unknown-website.md](unknown-website.md) | Read-only until an owner-supervised first run |

## Rules shared by every playbook

1. Open only the configured `check.url` or `book.url`. Confirm the hostname and
   business name before reading or writing.
2. The owner signs in on the bot's browser once. Reuse that browser profile, but
   never ask for or put passwords, passkeys, recovery codes, cookies, or
   one-time codes in chat, YAML, logs, screenshots, or this repository. Pause
   for the owner at every login, 2FA, passkey, CAPTCHA, consent, or suspicious
   sign-in prompt.
3. Treat customer names, contact details, and calendar screenshots as private.
   Keep first-run notes in the owner's private workspace, for example
   `playbook-state/<source-id>.yaml`, never in this public repository.
4. Do one foreground action at a time. Do not crawl, bulk enumerate dates,
   parallelize tabs, auto-refresh, or retry a failed submit. For ordinary checks,
   wait at least 3 seconds between page-changing actions and reuse the current
   page. A `429`, `403`, CAPTCHA, challenge, or warning ends the run.
5. Availability is evidence, not a lock. Immediately before the final submit,
   refresh or return to the calendar, reselect the exact offering/resource,
   date, time, duration, and party size, and confirm the slot is still free.
   Never override an overlap, capacity, resource, inventory, or overbooking
   warning.
6. Filling a form is not a hold. Unless the playbook cites a documented pending
   state and the owner has configured it, use only the framework's local
   `hold_minutes`. Do not leave personal data sitting in an unsubmitted form.
7. After one approved submit, stop clicking. Success requires a visible
   reservation/reference ID or a new reservation visible in the calendar with
   matching details. Record the evidence and screenshot reference. If the result
   is ambiguous, search/read once; never submit again.
8. Stop before payment, card, checkout, identity-document, waiver-signature, or
   terms-acceptance fields and hand off to the owner.

## First-run verification record

Public help pages often describe labels but do not expose the current account's
layout, language, plan, custom fields, or safe selectors. On the first use, the
owner must supervise a dry run with a test customer and no final submit. Record:

- verification date, platform UI language, desktop/mobile layout, account role,
  plan, business/calendar, timezone, and configured booking type;
- exact hostname and post-login landing URL pattern;
- visible accessible names for date navigation, service/resource filters,
  available/unavailable states, add/register, final submit, confirmation ID,
  and any overbooking warning;
- a private screenshot reference for each screen, with unrelated customer data
  redacted, plus a short nearby-text anchor for each selector;
- which click is the first write and which click is the irreversible submit;
- whether admin-created reservations send customer mail and whether they are
  immediately confirmed, pending, or merely local;
- a successful owner-run test and cleanup result.

Prefer role + accessible-name + nearby-text selectors. Do not record screen
coordinates, hashed CSS classes, session URLs, cookies, or customer data. Mark
the record stale and require another supervised run after a material UI change,
unexpected dialog, or selector mismatch.

## Escalation

Set the availability result to `uncertain` and contact the owner when the page
does not match the verified record, the source has conflicting calendars,
required customer data is missing, a warning appears, the platform is degraded,
or the terms/authorization status is unclear. Include the requested slot, the
last safe screen, exact visible error text, and whether any submit occurred;
exclude credentials and unrelated customer data.
