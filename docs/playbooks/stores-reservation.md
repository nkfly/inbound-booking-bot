# STORES 予約

Follow the [shared rules](index.md) first. STORES has more than one admin layout;
official help currently documents both a home page with service tiles and a
left-side menu. Match the live layout instead of assuming one.

## Login and session

Use an existing owner-authenticated browser. STORES recommends a separate
employee account and permissions for each person instead of sharing an owner
account; two-step authentication is generally required. The owner should create
the least-privileged account allowed by their contract, sign in, and complete
email codes/2FA themselves. The bot never stores a password or code and does not
use another employee's account.

## Check availability

1. Open **予約システム → カレンダー**, or **予約 → カレンダー** in the
   left-menu layout.
2. Choose day/week and filter to the exact service, staff, equipment, or room
   configured in `inventory.yaml`. STORES documents calendar views and staff
   filters, but not one universal “free” marker.
3. Inspect the entire requested duration plus buffer for reservations and
   blocks. A visually empty period is only evidence after the correct filters
   and timezone are visible.
4. Do not click **追加**, `+`, or an empty period during a check; those can open
   a write flow. Record live availability/block labels and selectors during the
   supervised first run.

Confirm that every reservation page sharing the resource uses the same
staff/equipment constraints. STORES documents that separate pages can otherwise
double-book. In approval mode, **承認待ち** requests do not reserve capacity by
default and multiple requests can target one slot; never report one as held or
confirmed.

## Create a reservation

After owner approval, re-open/reload the calendar and repeat the exact check.
Then:

1. Click **追加** (or the verified empty date/time in the desktop calendar).
2. At **顧客情報**, choose **選択**. Select the correct existing customer or
   use **顧客を追加** with only approved fields; click **完了**.
3. Set the exact menu, staff, date/time, and payment method. Stop if the flow
   requires card data or online checkout.
4. Review notification settings with the owner-configured policy. Official help
   notes that admin-created reservations can send a completion email only when
   the customer has an email address, and that merchant notifications differ.
5. Return to the calendar for an immediate race check before the final
   **登録**. If another reservation/block appeared, discard and hand off.
6. Click **登録** once, then verify the displayed result and the new calendar
   entry.

Admin-created reservations are documented as **承認済み** even when the public
booking page uses approval. Do not use admin registration as a “hold.” No
documented temporary hold was verified; use the local hold.

## Race conditions and failures

Treat any conflict, duplicate-customer ambiguity, plan/permission error,
unexpected charge, unavailable staff, changed notification text, or second
confirmation as a hard stop. If the response is ambiguous, inspect the target
calendar/customer once for the exact booking before escalating; never click
**登録** again.

## Politeness and terms

STORES' public terms prohibit account lending, excessive system load,
unauthorized access, and interference. They do not, in the sources reviewed,
grant unattended browser automation. The owner must confirm their agreement
permits this use. Follow the shared single-action pace and stop on throttling,
challenge, CAPTCHA, or security mail.

## Sources checked

- [Register phone/front-desk bookings in admin](https://reserve-faq.stores.jp/hc/ja/articles/28712696780825)
- [Register a booking from Calendar](https://reserve-faq.stores.jp/hc/ja/articles/32732538455321)
- [Calendar FAQ](https://reserve-faq.stores.jp/hc/ja/articles/45062611177753)
- [Separate employee login and 2FA guidance](https://reserve-faq.stores.jp/hc/ja/articles/64024517362841)
- [Approval-request handling](https://reserve-faq.stores.jp/hc/ja/articles/28712689940505)
- [Double-booking causes and configuration](https://reserve-faq.stores.jp/hc/ja/articles/57030984018841)
- [STORES common terms](https://stores.fun/legal/general-terms)
- [STORES 予約 merchant terms](https://stores.fun/legal/reserve-terms)

The admin navigation, registration labels, approval-state warning, and account
guidance are source-grounded. Exact availability markers, filters, custom
fields, notification defaults, confirmation ID, and selectors require
first-run verification.
