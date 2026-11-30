# Inventory

Availability lives on the owner's booking page, API, or calendar. `inventory.yaml` describes how to read it and how a reservation is placed. `local_store_is_source_of_truth` is false. Files under `data/` record what you did and hold a slot only for `hold_minutes` while the customer confirms.

An offering is one bookable product. Its `resource_id` is the physical or staff resource it consumes. Offerings that share a resource share `units_available`. A local overlap on that resource is a warning that you must re-check the external source before you confirm.

By default one booking uses one unit for `[start, end + buffer)`, whatever the party size. A party of three in one dressing room is one unit. When every guest needs their own unit (one stylist per person), the offering sets `units_per_guest`, and a booking uses party size × `units_per_guest` units at once. `party_size_max` × `units_per_guest` is never more than `units_available`, so every allowed party can fit on an empty day.

`resource_options` names the units of the pool that a customer may choose: stylists for 指名, or rooms. Each has a stable `id` and a public `name` per language. A booking that names options stores their ids in `resource_option_ids`; a named unit can hold only one booking at a time. Units that are not named, and guests with no preference, take any free unit. A request past these limits (bigger party, unknown name, nothing free) goes to the owner, as **Groups and named staff** in `docs/runtime.md` describes.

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
4. Reject a party size outside `party_size_min` and `party_size_max`, and a named option that is not in this offering's `resource_options`. Neither goes to the source.
5. Count the units used by local bookings in `pending_owner`, `confirmed`, or `held_local` with an unexpired hold that overlap `[start, end + buffer)` on that `resource_id`. Each uses party size × `units_per_guest`, or one without it. If those units plus the units this request needs are more than `units_available`, or a requested option is already named on one of those bookings, treat the slot as taken locally, and still tell the customer you must re-check the external source if any unit might have been released there.

Passing the preflight does not mean the slot is free. Alternatives you offer must pass steps 2 to 4 for the requested offering, not only appear free on the page.

## Result

Write `data/checks/CHK-YYYYMMDD-NNNN.yaml` before you tell the customer the result. `result` is `available`, `unavailable`, or `uncertain`. `evidence` quotes what you saw. Do not upgrade `uncertain` to `available`. When the party uses more than one unit, record `units_needed`. When the customer named options, record their `resource_option_ids`; `available` then means each named unit was free, and enough other units for the rest of the party.

## Check with the computer

Default method: `computer_use`.

1. Open `check.url` only. Do not follow a link to a different site than the owner configured.
2. Read the source's `playbook`, then use the hints. Read the page. Do not click reserve, buy, or pay during a check.
3. If a login wall appears, use an existing signed-in session on that computer if it is already there. Otherwise stop, set `uncertain`, and ask the owner to sign in themselves. Never ask them to paste a password into chat.
4. If a captcha or an anti-bot challenge appears, stop with `uncertain`. Do not try to solve it.
5. Read the requested date. Quote the label that means free or full. Every start time inside `[start, end + buffer)` must be free, not only the first one: a 150-minute visit needs five free 30-minute cells. A booking that uses one unit needs one free unit, and a label that means "at least one free" (○, △, "Open", 空き) is enough. A booking that uses several units, or names an option, needs proof of each: select each named stylist or room as the hints say, or read a count. "At least one free" does not prove two are free. If the page cannot show that, the result is `uncertain`. A label you cannot map to free or full with the hints, or a page that shows only the first cell of a long visit, is `uncertain`.
6. Capture a screenshot reference when the computer tool gives you one, in `screenshot_ref`.
7. Do not invent a nearby time. `alternatives` are times you actually saw.

## Check with an API

Call only `check.url`. `auth: connector` means the secret stays in the connector, not in the file. `auth: none` is for a public read. A 401, an unexpected body, or a URL that contains a token query means `uncertain` and a message to the owner. Do not add a token to the URL to make it work.

## Check Google Calendar

Use the calendar connector for `calendar_id`. Busy overlaps the visit, including buffer, means unavailable. If the connector is not connected, the source is unusable. Say so. Do not scrape a Google login.

## Check by asking the owner

`method: owner` means you cannot see a calendar. Do not invent a free slot. Send `owner_availability_uncertain` with the requested slot and wait. Tell the customer you are asking the shop with `availability_uncertain`. When the owner answers in their chat ("free", 「空いてる」, 「有空」), write the check file with `evidence` quoting the owner, then continue the booking flow on that thread as if the check had just finished.

## Place or hold

After the customer replies YES, check the hold expiry, then re-check the external source and write a new check file. A YES after `hold.expires_at` does not confirm. Set the booking `expired`, send `hold_expired`, and check again. A re-check that is no longer `available` sets the hold `expired` and sends `slot_taken` or `unavailable_no_alternatives`.

Then:

1. If approval is required, or the source's `book.method` is `handoff`, write the booking as `pending_owner`, send `booking_pending_owner`, send `owner_approval_request`, and stop. Do not touch the external site. `AUTO` does not skip this for `handoff`: nobody else can accept the booking.
2. On `APPROVE` from the owner channel, or immediately if approval is not required:
   - `book.method: handoff`: set `confirmed`, `external_reservation.status: not_submitted`, and send the owner `owner_booking_confirmed` and `owner_add_to_your_system`. The owner's approval is the confirmation. The owner, not you, blocks the time on their own system.
   - `computer_use` or `api`: perform the write described by the hints and URL. Stop if a payment, card, or checkout field appears. Do not type into it. Hand off with `booking_failed` and `owner_external_action_failed`.
   - `google_calendar`: create a private event only when `book.method` is `google_calendar`. `include_contact_in_event` stays false, so the event title may contain the offering and booking id, not the phone number or email.
3. Read back a confirmation code or event id. If you cannot see it, the booking is `failed`, not confirmed. Tell the customer `booking_failed`.
4. On success, set `external_reservation.status: confirmed`, store the reference, set the booking `confirmed`, notify the owner, and only then send `booking_confirmed`.

`on_failure: handoff` means a failed write becomes an owner task. `stop` means you stop and report, without a second attempt.

In `dry_run`, stop before step 2's external write. Record `external_reservation.status: not_submitted` with notes saying it is a dry run, or, in a fictional example, a reference marked fictional. Write routines to the ledger with an empty `grok_routine_ref` and do not register them.

## Cancel on the external site

A customer cancellation updates the local record immediately to `cancelled` and notifies the owner.

- `book.method: handoff`: the owner may have entered the booking in their own system. Always set `release_status: pending_owner` and send `owner_release_needed`. The owner replies `RELEASE <booking id>` when it is gone.
- `computer_use` or `api` with `external_reservation.status: confirmed`: if `require_owner_approval_before_external_cancel` is true, set `release_status: pending_owner` and send `owner_release_needed`. Do not click cancel on the site until the owner replies `APPROVE <booking id>`. If they release it themselves, they reply `RELEASE <booking id>`. If approval is not required, cancel on the site now, read back the result, and set `released` or `failed`.
- Nothing was submitted (`not_submitted`, and not `handoff`): `release_status: not_needed`.

Do not tell the customer the external copy is already gone.

## What you never do

Do not book a site that is not listed. Do not use someone else's account. Do not bypass a login. Do not keep retrying a submit that failed once without a new owner approval.
