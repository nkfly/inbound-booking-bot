# Hot Pepper Beauty / SALON BOARD

Follow the [shared rules](index.md) first. SALON BOARD is the merchant system;
Hot Pepper Beauty and Salon Direct are customer-facing channels whose
availability is synchronized from its schedule.

## Authorization, login, and first-run gate

Public pages confirm reservation/schedule management but the detailed current
manual and merchant agreement are account-gated. The public materials reviewed
do not grant bot automation. Until the owner has checked their current Recruit/
SALON BOARD contract and an owner-supervised first run has verified the current
UI, set `book.method: handoff`. Read-only browser checks also require the
owner's confirmation that this use is allowed.

The owner signs in at the configured SALON BOARD login in the bot's browser and
handles password, security challenge, and any second factor. Never store them.
Verify the salon name and account role after login. Do not use a public Hot
Pepper customer account to impersonate a customer.

## Check availability

1. Open the schedule for the exact date and select the relevant staff and, for
   applicable salon types, equipment.
2. Use the refresh control captured in the private first-run record before
   reading. Existing reservations and schedule blocks occupy capacity. Inspect
   the entire menu duration and any equipment requirement.
3. SALON BOARD states that its schedule drives Hot Pepper Beauty's available/
   unavailable display. For a customer-facing cross-check, open only the
   configured salon booking page, select the exact coupon/menu, staff, party,
   and date, and read the published marker. Do not proceed into customer details.
4. If admin and public views disagree, return `uncertain` and hand off.

The current accessible names, colors, refresh control, schedule-block label,
resource layout, and Hot Pepper symbols must be captured privately on first
use.

## Create a reservation

Only after contract permission, first-run verification, and owner approval:

1. Refresh and re-check staff, equipment, salon capacity, duration, and the
   public page immediately before writing.
2. Select the verified empty staff/time cell, open the new-reservation flow,
   and enter the exact date/time, staff/equipment, menu/coupon, and approved
   customer data.
3. Review all fields and notifications. Stop before Smart Payment or any card
   flow.
4. Click the verified final register control once.
5. Refresh the schedule and verify one matching reservation. Capture its stable
   reference if shown; otherwise record the exact schedule evidence. If the
   framework requires a reference and none exists, mark the write failed and
   hand off.

Current official public docs do not document conflict-dialog behavior, so every
staff/salon capacity warning is a hard stop. No temporary hold was verified.
Never create a schedule block as a hold unless the owner has explicitly
designed and approved that separate workflow.

## Failures and politeness

Stop on stale schedule warnings, overlap/capacity warnings, customer match
ambiguity, a Hot Pepper-origin reservation with restricted fields, payment,
maintenance, challenge, or mismatch from the first-run record. Make no second
submit. Use one tab and human-paced navigation; do not enumerate salons,
coupons, staff, or dates. Escalate to the owner or SALON BOARD's help desk.

## Sources checked

- [SALON BOARD features](https://salonboard.com/function/)
- [SALON BOARD overview and Hot Pepper synchronization](https://salonboard.com/about/)
- [SALON BOARD FAQ](https://salonboard.com/faq/)
- [Recruit service description](https://www.recruit.co.jp/service/beauty/s01/)
- [SALON BOARD login](https://salonboard.com/login/)

These official public sources verify the product capabilities and
synchronization, but not the complete current click path. All admin selectors,
write steps, authentication behavior, warnings, and confirmation evidence are
therefore explicitly first-run verification items.
