# RESERVA

Follow the [shared rules](index.md) first.

> **Automation prohibition:** RESERVA's published business terms prohibit
> mechanical data acquisition, analysis, and operation using robots, crawlers,
> scraping, AI/ML, or similar automated means, and prohibit unapproved methods
> of using the reservation service. Do not use computer-use automation on
> RESERVA unless the owner has written authorization from RESERVA covering this
> exact use. Record only the permission reference (not confidential contract
> text) in the private first-run state. Without it, use `method: owner` or
> `book.method: handoff`.

The workflow below is for an authorized, owner-supervised configuration or for
the owner to follow manually; it does not override those terms.

## Login and session

The owner signs in to the admin account and handles credentials and the emailed
one-time password. RESERVA documents optional two-factor authentication on
eligible plans and mandatory two-factor authentication for administrators when
RESERVA Payment is used; the code expires after 30 minutes. Never read, type,
store, or log that code. Verify the reservation-site/business identity after
login.

## Check availability

1. Open **管理 → 予約管理 → 予約確認 → 予約カレンダー**.
2. Set the exact date/view and filter by service/menu, staff, room, facility,
   and equipment as applicable. Enable display of unavailable information where
   relevant.
3. Existing reservation bands and gray unavailable bands consume capacity.
   Because RESERVA supports several site types, also use the booking form's
   documented **指定した日時の空き状況を調べる** / **上記日時空き確認** or
   **空き状況カレンダー** for the exact service and party.
4. Do not infer availability from an empty band alone and do not click an empty
   calendar period during a check; it can open registration.

Record the live site's exact labels, type, filters, timezone, unavailable-band
setting, and selectors during the authorized first run.

## Create a reservation

After owner approval and an immediate re-check:

1. From the reservation calendar choose **予約登録** or the verified empty
   period.
2. Enter only approved customer/visitor data; select the exact service/menu,
   party size, staff/room/facility, options, and date/time. Field names vary by
   service, staff, school/event, facility, and lodging site types.
3. Run the on-form availability check again immediately before submit.
4. If RESERVA shows any full-slot, limit, capacity, equipment, option-stock, or
   consecutive-slot warning, stop. Official help says an admin can click
   **登録する** in such a warning to force a booking; the bot must never do so.
5. Stop on advance card payment or file-upload requirements. Otherwise click
   the normal final **登録する** once and verify the reservation in calendar or
   list with its reservation number.

Admin registration can immediately confirm flows that would otherwise be
lottery/approval based. It is not a hold. No safe temporary hold was verified;
use the local hold and hand off if the owner needs a pending application.

## Failure handling and rate

Terms denial, missing written permission, warning dialogs, mismatched site type,
payment, login/2FA, missing capacity, or ambiguous submit results all require
handoff. Do not retry. Even with authorization, use one tab and the shared
human-paced limits; any platform-provided authorization limits are stricter.

## Sources checked

- [RESERVA business terms](https://biz.reserva.be/terms-business/) — prohibited
  automated/mechanical access and operation
- [Reservation calendar display](https://support.reserva.be/hc/ja/articles/51584378313753)
- [Admin registration — service type](https://support.reserva.be/hc/ja/articles/5259766152089)
- [Admin registration — facility type](https://support.reserva.be/hc/ja/articles/5274164805273)
- [Admin registration — lodging type](https://support.reserva.be/hc/ja/articles/5276874396441)
- [Two-factor authentication](https://support.reserva.be/hc/ja/articles/12616270898969)

Navigation, form availability controls, forced-overbooking warnings, immediate
confirmation caveats, 2FA, and the automation prohibition are source-grounded.
Account type, selectors, custom fields, and confirmation presentation require
an authorized first-run verification.
