# Google Calendar appointment schedules

Follow the [shared rules](index.md) first. This playbook covers public appointment
booking pages. If `method: google_calendar` uses a connected calendar instead,
follow `docs/inventory.md`; do not scrape a signed-in Calendar UI as a substitute
for a missing connector.

## Login and session

Reading a public booking page normally needs no owner login. Signed-in Calendar
work requires the owner to authenticate in the browser or connect the approved
calendar connector. The owner handles passwords, passkeys, Google prompts,
security keys, and two-step verification. Never ask for backup codes or store
session material. Verify the Google account, target calendar, appointment
schedule, and timezone before any owner-side action.

Google documents that it may reject sign-in from browsers controlled through
software automation. If that message appears, do not change user agents,
disable protections, or repeatedly retry; use the connected calendar method or
hand the session to the owner.

## Check availability on a booking page

1. Open the exact configured booking-page URL. Google says booking pages are
   public; verify the displayed owner/business and appointment title.
2. Select the requested date and read only slots the page offers for the exact
   schedule. Confirm displayed timezone, duration, party assumptions, and any
   minimum notice. The default minimum notice can be four hours.
3. An offered time is evidence of availability, but not a lock. Google can hide
   busy times and enforce buffers, daily limits, and checked calendars; tentative
   or unaccepted events may not block availability.
4. Record actual available/unavailable accessible names and date navigation on
   first use. Do not enumerate dates or open the booking form during a check.

The owner should configure **Check calendars for availability** for every
relevant calendar and include co-host calendars when needed. Google notes that
co-host availability is not checked by default. If that configuration is not
verified, availability is `uncertain`.

## Book through the public page

There is no documented temporary hold. After owner approval:

1. Reload the booking page and confirm the exact slot is still offered.
2. Select it and enter only the configured booking form fields. Email
   verification may be required for people not signed into Google; stop and ask
   the customer/owner to complete that verification rather than reading their
   code.
3. Stop if payment is enabled or any payment field appears.
4. Review business, appointment title, date, time, timezone, duration, name, and
   email. Return to the slot list for a final availability check if the flow
   permits without losing data; otherwise require that the elapsed time since
   reload is under one minute.
5. Click the verified final booking control once.
6. Success requires a confirmation screen/email evidence and the matching event
   on the owner's calendar (through the configured connector or owner check).
   Record the event/reference ID when available. If either side is missing,
   hand off without resubmitting.

Do not create an ordinary Calendar event when the source is configured as an
appointment booking page: that bypasses its form, limits, and notifications.
Conversely, when `book.method: google_calendar` is configured, create only the
private event described in `docs/inventory.md`.

## Race conditions, terms, and failures

If the slot disappears, the page says it is no longer available, calendar and
booking page disagree, email verification cannot be completed, or the event is
missing, stop. Google Terms prohibit abuse/interference and automated access
that violates machine-readable instructions. Respect the booking page's
instructions, do not crawl or bulk-query it, and prefer the configured Calendar
connector for owner-calendar access. CAPTCHA, rate limit, unusual-traffic
warning, or account challenge requires owner handoff.

## Sources checked

- [Create an appointment schedule](https://support.google.com/calendar/answer/10729749)
- [Update appointment availability](https://support.google.com/calendar/answer/11423292)
- [Share an appointment schedule](https://support.google.com/calendar/answer/10733297)
- [How appointment schedules work](https://support.google.com/calendar/answer/11608416)
- [Cancel booked appointments](https://support.google.com/calendar/answer/10737245)
- [Google two-step verification](https://support.google.com/accounts/answer/185839)
- [Sign in with a supported browser](https://support.google.com/accounts/answer/7675428)
- [Google Terms of Service](https://policies.google.com/terms)

Public visibility, busy-time behavior, schedule controls, minimum notice,
calendar/co-host caveats, cancellation effects, authentication, and terms are
source-grounded. Booking-form selectors, email-verification presentation,
payment configuration, and confirmation/event IDs require first-run
verification.
