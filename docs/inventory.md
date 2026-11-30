# Inventory

Availability lives on the owner's booking page, API, or calendar. `inventory.yaml` describes how to read it and how a reservation is placed. `local_store_is_source_of_truth` is false. Files under `data/` record what you did and hold a slot only for `hold_minutes` while the customer confirms.

An offering is one bookable product. Its `resource_id` is the physical or staff resource it consumes. Offerings that share a resource share `units_available`. A local overlap on that resource is a warning that you must re-check the external source before you confirm.

Every source has a repository-relative `playbook` under `docs/playbooks/`. Read
the [playbook index](playbooks/index.md), then that source's playbook before its
first check or write in a session. The playbook adds system-specific navigation,
terms cautions, race checks, and first-run verification; the source's URLs and
hints still identify the owner's actual page. If the configured site and
playbook do not match, return `uncertain` and ask the owner to fix the source.

## Local preflight

Do this before any browser or API call.

1. Resolve the date in `business.timezone`. "Tomorrow" and 「明日」 use that clock. If a numeric date is ambiguous, ask. Show the ISO date in the summary.
2. If the weekday has no ranges, or the date is in `closed_dates`, send `closed_day`. Do not browse.
3. A start is legal when it aligns to `slot_grid_minutes`, and `start + duration_minutes` is still inside one open range on that day. The buffer is extra time the resource stays busy after `end`. It is not shown as the customer's end time. Visits do not cross midnight in this phase.
4. Reject a party size outside `party_size_min` and `party_size_max`.
5. Count local bookings in `held_local`, `pending_owner`, or `confirmed` that overlap `[start, end + buffer)` on that `resource_id`. If they already use every unit, treat the slot as taken locally and still tell the customer you must re-check the external source if any unit might have been released there.

Passing the preflight does not mean the slot is free.

## Result

Write `data/checks/CHK-YYYYMMDD-NNNN.yaml` before you tell the customer the result. `result` is `available`, `unavailable`, or `uncertain`. `evidence` quotes what you saw. Do not upgrade `uncertain` to `available`.

## Check with the computer

Default method: `computer_use`.

1. Open `check.url` only. Do not follow a link to a different site than the owner configured.
2. Read the source's `playbook`, then use the hints. Read the page. Do not click reserve, buy, or pay during a check.
3. If a login wall appears, use an existing signed-in session on that computer if it is already there. Otherwise stop, set `uncertain`, and ask the owner to sign in themselves. Never ask them to paste a password into chat.
4. If a captcha or an anti-bot challenge appears, stop with `uncertain`. Do not try to solve it.
5. Read the requested date. Quote the label that means free or full. If the offering has `units_available` greater than 1, count free units. If you cannot count, return `uncertain`.
6. Capture a screenshot reference when the computer tool gives you one, in `screenshot_ref`.
7. Do not invent a nearby time. `alternatives` are times you actually saw.

## Check with an API

Call only `check.url`. `auth: connector` means the secret stays in the connector, not in the file. `auth: none` is for a public read. A 401, an unexpected body, or a URL that contains a token query means `uncertain` and a message to the owner. Do not add a token to the URL to make it work.

## Check Google Calendar

Use the calendar connector for `calendar_id`. Busy overlaps the visit, including buffer, means unavailable. If the connector is not connected, the source is unusable. Say so. Do not scrape a Google login.

## Check by asking the owner

`method: owner` means you cannot see a calendar. Do not invent a free slot. Send `owner_availability_uncertain` with the requested slot and wait. Tell the customer you are asking the shop.

## Place or hold

After the customer replies YES, re-check the external source and the hold expiry. A YES after `hold.expires_at` does not confirm. Send `hold_expired` and check again.

Then:

1. If approval is required, write the booking as `pending_owner`, send `booking_pending_owner`, send `owner_approval_request`, and stop. Do not touch the external site.
2. On `APPROVE` from the owner channel, or immediately if approval is not required:
   - `book.method: handoff`: set `confirmed`, `external_reservation.status: not_submitted`, and notify the owner with `owner_booking_confirmed`. The owner's approval is the confirmation.
   - `computer_use` or `api`: perform the write described by the hints and URL. Stop if a payment, card, or checkout field appears. Do not type into it. Hand off with `booking_failed` and `owner_external_action_failed`.
   - `google_calendar`: create a private event only when `book.method` is `google_calendar`. `include_contact_in_event` stays false, so the event title may contain the offering and booking id, not the phone number or email.
3. Read back a confirmation code or event id. If you cannot see it, the booking is `failed`, not confirmed. Tell the customer `booking_failed`.
4. On success, set `external_reservation.status: confirmed`, store the reference, set the booking `confirmed`, notify the owner, and only then send `booking_confirmed`.

`on_failure: handoff` means a failed write becomes an owner task. `stop` means you stop and report, without a second attempt.

## Cancel on the external site

A customer cancellation updates the local record immediately to `cancelled` and notifies the owner. If an external reservation exists and `require_owner_approval_before_external_cancel` is true, set `release_status: pending_owner` and send `owner_release_needed`. Do not click cancel on the site until the owner approves. Do not tell the customer the external copy is already gone.

## What you never do

Do not book a site that is not listed. Do not use someone else's account. Do not bypass a login. Do not keep retrying a submit that failed once without a new owner approval.
