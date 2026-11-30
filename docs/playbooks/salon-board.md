# Hot Pepper Beauty / SALON BOARD

Follow the [shared rules](index.md) first. SALON BOARD is the merchant system;
Hot Pepper Beauty and Salon Direct are customer-facing channels whose
availability is synchronized from its schedule.

## Authorization, login, and first-run gate

Public pages confirm reservation/schedule management but the detailed current
manual is account-gated. Recruit's published HOT PEPPER Beauty terms, which
cover SALON BOARD, prohibit using the service by methods Recruit has not
approved. Computer-use automation therefore requires Recruit authorization for
this exact use; owner approval alone is not sufficient. Until that authorization
and an owner-supervised first run exist, use `method: owner` and
`book.method: handoff`.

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
   configured salon booking page, choose **空席確認・予約する**, select the exact
   coupon/menu, staff, party, and date, and read the published marker. Official
   customer help documents **◎** as selectable; verify other live markers during
   first use. Do not proceed into customer details.
4. If admin and public views disagree, return `uncertain` and hand off.

The current accessible names, colors, refresh control, schedule-block label,
resource layout, and Hot Pepper symbols must be captured privately on first
use.

Do not treat a customer-side **仮予約** request as confirmed: Recruit documents
it as pending the salon's response. **即時予約** is confirmed only when the
browser operation completes. The completion page is the primary success
evidence; if it is absent, check My Page **予約履歴** for **予約確定** rather than
re-submitting. The bot must not use or create a customer's Recruit account to do
this check.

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
coupons, staff, or dates. An expired admin session also requires owner re-login.
Escalate to the owner or SALON BOARD's help desk.

## Sources checked

- [SALON BOARD features](https://salonboard.com/function/)
- [SALON BOARD overview and Hot Pepper synchronization](https://salonboard.com/about/)
- [SALON BOARD FAQ](https://salonboard.com/faq/)
- [Recruit service description](https://www.recruit.co.jp/service/beauty/s01/)
- [SALON BOARD login](https://salonboard.com/login/)
- [HOT PEPPER Beauty public booking flow](https://recruit-help.jp/hpb/s/article/000003372)
- [Immediate versus provisional reservations](https://recruit-help.jp/hpb/s/article/000003351)
- [How to verify booking completion](https://recruit-help.jp/hpb/s/article/000003386)
- [HOT PEPPER Beauty / SALON BOARD merchant terms](https://cdn.p.recruit.co.jp/terms/hpb-t-1009/index.html)

These official public sources verify the product capabilities and
synchronization, customer-side state labels, and authorization restriction, but
not the complete current admin click path. All admin selectors, write steps,
authentication behavior, warnings, and confirmation presentation are therefore
explicitly first-run verification items.
