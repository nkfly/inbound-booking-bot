# Airリザーブ (AirRESERVE)

Follow the [shared rules](index.md) first. Airリザーブ has two materially
different calendars: **自由受付タイプ** (free受付) and **事前設定タイプ**
(pre-set slots). Record the owner's type during first-run verification and stop
if the screen does not match it.

## Login and session

Use the owner-configured Airリザーブ URL and existing browser session. Air's
help says login uses an AirID or email address and password; configured
two-step authentication then asks for an authenticator or SMS code, and
multi-store accounts ask for a store. The owner performs all of those steps.
The bot must verify the selected store after login and must not save credentials
or codes. Fixed-IP restrictions can also return the user to login; escalate
rather than retrying.

## Check availability

### 自由受付タイプ (admin calendar)

1. Open **予約カレンダー**, select the exact date and the correct
   staff/resource filter, and use day or week view.
2. Official help describes outside-hours cells as gray and empty available
   cells as white. Treat this only as a starting label: verify the live account's
   colors, accessible names, duration, resource, and menu on first use.
3. Count the whole service duration plus configured buffer. Existing
   reservations or resource conflicts make the slot unavailable. During a check,
   do not click the empty cell because that opens new-reservation registration.

### 事前設定タイプ (admin or public page)

Select the exact menu and date. A slot is available only when the reservation
frame exists, is within its受付 period, and has enough remaining capacity for
the party. Record the account's actual availability/full labels from the public
page during first-run verification; they are not specified generically here.

## Create a reservation

Only after owner approval and the immediate re-check:

- **自由受付タイプ:** click the verified empty calendar cell, select the
  correct menu/resource, proceed to registration, enter only approved customer
  fields, review, then click **登録する** once.
- **事前設定タイプ:** open the correct reservation frame, choose
  **新規予約を登録する**, enter approved fields, review, then click
  **登録する** once.

Admin registration can intentionally overbook an occupied/full period.
Therefore any occupied cell, capacity message, or second confirmation is a hard
stop even if Airリザーブ offers a way to continue. Admin registration for a
menu that supports online payment is documented as using on-site payment for
the free受付 flow; nevertheless stop if any payment/card field appears.

No documented form-level hold was verified. A pre-set menu can be configured
for **仮予約** on the public booking page, but that is a business setting, not a
temporary browser lock. Use it only if the owner has explicitly configured and
verified that workflow; otherwise use the local hold.

Success requires the new reservation to appear in **予約カレンダー** or
**予約検索** with the exact date, time, menu, resource, party, and a stable
reservation reference. If registration returns an error or the result is
ambiguous, search once and hand off; do not submit again.

## Politeness, terms, and failure handling

Airリザーブ's published terms prohibit using the service by methods Recruit has
not approved. Computer-use automation therefore requires Recruit authorization
for this exact use; owner approval alone is not sufficient. Without it, use
`method: owner` and `book.method: handoff`. With authorization, obey its limits
and use human-paced, single-slot actions under the shared rate rules. CAPTCHA,
repeated login, fixed-IP rejection, maintenance, an unexpected store,
notification/payment settings, or an overbooking prompt requires owner handoff.

## Sources checked

- [Login/logout (Airリザーブ)](https://faq.airreserve.net/hc/ja/articles/202147129)
- [AirID two-step authentication](https://faq.airid.airregi.jp/hc/ja/articles/52958876537113)
- [Admin calendar — 自由受付タイプ](https://faq.airreserve.net/hc/ja/articles/201767449)
- [Register a reservation — 自由受付タイプ](https://faq.airreserve.net/hc/ja/articles/202744735)
- [Register a reservation — 事前設定タイプ](https://faq.airreserve.net/hc/ja/articles/202744745)
- [Create a reservation frame — 事前設定タイプ](https://faq.airreserve.net/hc/ja/articles/202146859)
- [Airリザーブ terms](https://cdn.p.recruit.co.jp/terms/rsv-t-1003/index.html)

The documented navigation and warnings above are source-grounded. Account
colors/selectors, public-page labels, custom fields, notification behavior, and
the final confirmation presentation require first-run verification.
