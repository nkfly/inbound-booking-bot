# Walkthrough: a fresh owner (Tokyo hair salon)

A dry run of this framework by an agent that starts cold. The owner is fictional. Every customer message below was simulated, and every record the agent wrote is in [`examples/tokyo-salon/`](../../examples/tokyo-salon/README.md), which the validator checks.

Margin notes marked **Gap** point at a place where the phase 1 text failed this run. Each one is fixed in the docs, templates, or validator, and is listed in [README.md](README.md).

## The owner

- 林 (Lin) runs **Komorebi Hair Ebisu**, a two-chair salon in Ebisu, Tokyo, as a sole proprietor.
- Lin writes to Grok Bot in 繁體中文 and reads Japanese. Customers who reach the shop on X write in English.
- Real bookings live on a public salon portal (fictional, not Hot Pepper Beauty). It has no API. Lin enters bookings in the portal's admin screen by hand.
- Closed Tuesdays. Open 10:00-20:00. A cut takes 60 minutes; cut and color takes 150.

## Setup

Lin types: 「請閱讀 https://github.com/nkfly/inbound-booking-bot ，並幫我完成設定。」

### Read and clone

The agent opens `AGENT.md`, sees the zh-TW `owner_setup_sentence`, and reads `framework.yaml` `read_order.setup`: ten files, roughly 900 lines, before the first question.

It clones the repository onto Grok Bot's computer, because the `validator` gate runs `python3 tools/validate.py`, and picks `~/inbound-booking-bot-data/komorebi-hair/` as the workspace. Both paths go into Grok Bot's memory.

> **Gap.** The phase 1 text never said to clone. An agent that only browsed GitHub reached the `validator` gate with no way to pass it. It also never said how a later session or routine finds the workspace. `AGENT.md` now covers both.

It copies `config/templates/` and sets `fixture: owner`.

> **Gap.** The template had no `data/setup-status.yaml`, `data/routines.yaml`, or `data/audit.jsonl`, although setup says to update the first after every gate. They now ship in the template.

### Gate `language`

Lin's message has Han characters, no kana, and traditional forms (請, 設定), so the owner language is `zh-TW`.

> **Gap.** Setup said to detect the owner "the same way `docs/runtime.md` detects a customer". That file is not in the setup read order, and its answer to "not sure between ja and zh" is a customer template. The owner rule is now in `docs/setup.md`. The doc lint also showed `welcome` was never sent anywhere.

| | |
| --- | --- |
| Agent | `welcome`, `confirm_owner_language` with 繁體中文 |
| Lin | YES |
| Agent | `ask_customer_languages` |
| Lin | 客人只用英文就好。判斷不出來的時候也用英文。 |

Written: `languages.owner: zh-TW`, `customers: [en]`, `customer_default: en`.

> **Gap.** No prompt asked which customer languages to serve. The defaults (`en`, `ja`, `zh-TW`) would have stayed, and Lin would have had to write FAQ answers in Japanese for a market she does not want. Added `ask_customer_languages`.

### Gate `business_profile`

`explain_scope`, `explain_phase_boundary`, then `ask_business_identity`. Lin gives the names, `salon`, sole proprietor, 「惠比壽站西口步行 3 分鐘，麵包店二樓」, and the postal code. The agent writes a one-sentence `description` and reads it back.

> **Gap.** `business.description` is required (10+ characters) but no prompt asked for it. The template's `postal_code: "000-0000"`, `id: replace-me`, and `@replace_me` handles are not `TODO:` (their formats forbid it), and an owner workspace still containing all of them passed the validator. The prompt now asks for the description and postal code, and the validator rejects those stand-ins when `fixture` is `owner`.

### Gate `x_connector`

`explain_x_permissions`, `explain_x_not_needed`, `ask_x_connect`. Lin connects the shop account in the connector. The agent sets `x.handle`, `business.x_handle`, `x.connected: true`.

| | |
| --- | --- |
| Agent | `ask_public_replies` |
| Lin | DM ONLY |

> **Gap.** Step 4 said "Ask whether public replies are wanted", but there was no prompt for it, and the template default is `accept_public_replies: true`. Added `ask_public_replies`.

With `DM ONLY` the poll routine never reads mentions. A public post asking the salon for a slot gets no reply at all; the customer has to send a DM.

The X channel steps from `docs/setup.md` come next, in order:

| | |
| --- | --- |
| Agent | `ask_x_send_mode` |
| Lin | OWNER |
| Agent | `explain_x_automated_label`, then the `x_profile_bio` line in English with `@lin_owner_demo` filled in |
| Lin | DONE @lin_owner_demo |
| Agent | `ask_x_dm_settings` |
| Lin | DONE |
| Agent | `ask_x_read_test` |
| Lin | sends TEST from `@lin_owner_demo` to the shop, then says 傳好了 |
| Agent | reads the shop's DMs once, finds TEST as text, does not reply |

Written: `x.send_mode: owner_approves_each`, `x.automated_label` set with `@lin_owner_demo`, `x.dm_requests_from_everyone: true`, `x.read_test: passed`, and an `x_dm` channel in `handoff.yaml` for `@lin_owner_demo` with its numeric `x_user_id`. That channel makes Lin's own account an owner channel, so her TEST and any later message from it are never treated as a customer. `x.poll`, `x.quiet_hours`, and `x.limits` stay at the template defaults: replies within about 10 minutes, every 30 minutes between 22:00 and 08:00.

Because Lin chose OWNER, every X message the agent writes is a draft card in her Grok Bot chat. She presses Send, edits, or discards it. The agent never treats a draft as delivered; the next poll reads the shop's sent messages and marks the outbox item `sent`.

### Gate `inventory`

`ask_offerings`: Lin lists 剪髮 60 min and 剪髮＋染髮 150 min, two stylists, one guest per stylist.

> **Gap.** `unit_kind` had no value for a stylist, and the prompt's list ("room, seat, table, experience, rental, or guide") did not even match the schema enum. Nothing said how many units one booking uses: is a party of two at a salon two stylists, while a party of two at the kimono shop is one dressing room? Now `staff` exists, one booking uses one unit, and per-guest units are written as `party_size_max: 1`.

`ask_hours`: Tuesday closed, 10:00-20:00, 30-minute grid, year-end closure.

`ask_inventory_source`: the portal page URL. `ask_browser_hints`: choose the menu first, leave the stylist as 指名なし, ◎ ○ △ mean free, × full, － and TEL not bookable on the web, never press 予約する.

> **Gap.** `docs/inventory.md` said "If the offering has `units_available` greater than 1, count free units. If you cannot count, return `uncertain`." The portal shows ○ or △, never a count, so every check would have been `uncertain`. It also never said that a 150-minute visit needs all five 30-minute cells free. Both rules are fixed.

Lin says the portal is for customers; the agent must never submit it, and she types bookings into the admin screen herself. That is `check.method: computer_use` with `book.method: handoff`.

The playbook comes from `docs/playbooks/index.md`. Lin confirms the portal is not Hot Pepper Beauty: for SALON BOARD, `docs/playbooks/salon-board.md` forbids browser checks without Recruit's authorization, and the source would have been `check.method: owner`, with Lin answering every availability question herself. This fictional portal gets `docs/playbooks/unknown-website.md`, so checks are read-only. Before the first live check, Lin supervises one run in which the agent reads a time she knows is free and one she knows is full.

`ask_approval_policy`: Lin says KEEP.

> **Gap.** With `book.method: handoff`, `docs/inventory.md` said "immediately if approval is not required: set `confirmed` … The owner's approval is the confirmation", which is circular under AUTO. No template told the owner to block the slot in the admin screen, so a portal customer could take the same time. Now a `handoff` source always goes to `pending_owner`, and after APPROVE the owner gets `owner_add_to_your_system`. The validator enforces `owner_approval.required` for those bookings.

### Gate `faq`

`ask_faq`. Lin answers in 繁體中文: prices (剪髮 6600 日圓，剪髮＋染髮 13200 日圓起), payment at the salon, no deposit, a 24-hour notice request, hours, and access. She has no answer about balayage, and that is fine: it is not a required id.

> **Gap.** The gate required answers "in every customer language" that "are the owner's words". Lin does not write English. Setup now lets the agent translate, copying every number exactly, keeps Lin's original under `zh-TW`, and asks her to accept it with `confirm_translations`.

| | |
| --- | --- |
| Agent | `confirm_translations` with English |
| Lin | 「13200 日圓起」翻成 "starts at 13200 yen" 可以。YES |

### Gate `handoff`

`ask_handoff`. Lin wants notices in this chat, a copy to email, replies within about 20 minutes during salon hours, and Chinese command words (核准, 交還, 已到, 未到).

> **Gap.** "Send `owner_handoff` on the owner channel" never defined the owner channel. `handoff.yaml` could list only `x_dm`, `email`, or `phone`. The agent cannot phone anyone, and may not be able to send email or reach the owner's personal X account. `grok_chat` is now a channel type, the validator requires it, and the others are optional copies.

### Gate `reminders`

`ask_reminder_offsets`. Lin keeps 24h and 2h, the 30m grace, and 21:00 (after the 20:00 close plus grace).

> **Gap.** The sweep marked a no-show and messaged the customer whenever a visit ended without an `ARRIVED`. A sole stylist who forgets to type ARRIVED would have every customer told they were a no-show. Now `auto_mark_no_show` defaults to false and the sweep asks the owner with `owner_arrival_unmarked`.

### Gates `safety_ack`, `validator`, `go_live`

`safety_summary` → Lin sends `YES I UNDERSTAND`. The validator printed `OK` on the second run; the first run reported the template's `https://example.com/replace-with-your-booking-page` still in the `book` block, which the agent had forgotten to remove when it switched to `handoff`.

Lin role-played two customers in a rehearsal copy (see **Rehearsal** in `docs/setup.md`) and then deleted it.

> **Gap.** Dry-run role-play had nowhere to write. Writing into the owner workspace would consume `BK-2026-0001` and block real slots in the local preflight.

`go_live_question` → `YES GO LIVE`. The agent sets `mode: live` and, before rerunning the validator, creates `data/x-sync.yaml` with the DM watermark at the newest message already in the inbox (Lin's TEST), so nothing from before go-live is answered as new. It registers the `x_poll` routine every 10 minutes with the instruction from **X poll routine** in `docs/runtime.md`, and the daily sweep with the instruction from **Daily sweep**. Both go into `data/routines.yaml` with their `grok_routine_ref`. The validator then prints `OK`; without the scheduled poll it would have refused a live workspace.

> **Gap.** Reminders had a routine instruction; the sweep did not.

The agent tells Lin that messages reach it only through the poll, so a customer waits up to about 10 minutes plus the time she takes to press Send. It also tells her that `PAUSE ALL` in the owner chat stops every reply, draft, and reminder, and `RELEASE ALL` resumes them.

## Conversations

Times are Japan time. Each scenario's full text is in the conversation file named in its heading. The tables give each turn's catalog keys and the rule that picked them.

Every **Agent** row that reaches a customer was a draft that Lin sent. Its time is when she pressed Send; the agent wrote the draft about 15 seconds earlier. Each one is an outbox item in the conversation file with `send_mode: owner_approves_each` and `status: sent`: replies are `out-<customer message id>-1`, follow-ups such as an availability result or `booking_confirmed` are `out-notice-…`, and reminders are `out-reminder-<routine id>-1`. Each customer message and each sent message keeps its X event id, and `data/x-sync.yaml` holds the last ones.

### 1. FAQ, booking, reminder, late, arrived (`x_70000001.yaml`, `BK-2026-0001`)

| When | Who | What | Rule |
| --- | --- | --- | --- |
| 11-30 17:10 | Emma | "Do you do balayage? And how much is a women's cut?" | |
| 17:10 | Agent | draft `out-m-c1-1`: `ai_disclosure`, `ai_or_human`, FAQ `prices`, `faq_unknown` | intent 14: quote each covering answer; unknown part gets `faq_unknown` |
| 17:10 | Lin | presses Send on the draft card | the next poll marks it `sent` |
| 17:12 | Emma | "I'll just get a cut then. Thursday Dec 3 at 3pm?" | |
| 17:12 | Agent | `ask_name`, `ask_contact` | party size filled because min = max = 1 |
| 17:14 | Emma | name, email, "No special requests." | |
| 17:14 | Agent | `checking_availability`; check `CHK-20261130-0001`: ○ ○ | |
| 17:15 | Agent | `available`, `confirm_details` with place = FAQ `access`, price note = the cut sentence | follow-up `out-notice-BK-2026-0001-held-1`; hold to 17:35, counted from when Lin sent it |
| 17:16 | Emma | YES | confirm phrase, whole message; `reminder_consent: true`, because `confirm_details` said reminders follow and how to STOP them |
| 17:17 | Agent | re-check `CHK-20261130-0002`, `booking_pending_owner` | `handoff` source → owner |
| 17:25 | Lin | `APPROVE BK-2026-0001` (owner chat) | |
| 17:25 | Agent | `booking_confirmed`; to Lin `owner_booking_confirmed`, `owner_add_to_your_system`; two reminder routines | |
| 12-02 15:00 | Agent | `reminder` (24h), ending with the STOP line | `out-reminder-BK-2026-0001-24h-1`; Lin sent the routine's draft |
| 15:30 | Emma | "Yes! Thank you" | intent 8: reply to a reminder |
| 15:30 | Agent | `thanks_confirmed_attendance` | reminder `replied_confirm` |
| 12-03 13:00 | Agent | `reminder` (2h) | |
| 14:50 | Emma | "Running about 10 minutes late, sorry!" | intent 11 |
| 14:50 | Agent | `relayed_to_owner`; to Lin `owner_relay` | |
| 15:08 | Emma | "I'm here!" | intent 11 |
| 15:08 | Agent | `thanks_on_site`; to Lin `owner_customer_reports_on_site` | |
| 15:09 | Lin | `ARRIVED BK-2026-0001` | |
| 21:00 | Sweep | `completed` | |

> **Gaps hit here.** Two questions in one message had no rule ("apply the first match"). `faq_unknown` offers "I can ask the owner" with no procedure behind it; accepting now means handoff. The reminder says "Reply YES", but YES counted only in `pending_customer_confirm`. A customer saying they arrived had templates (`thanks_on_site`) but no intent, and "running late" had neither. The price note had to paste the whole `prices` answer. The `{place}` line had to come from `meeting_point`, which exists only in one language. `ARRIVED` before the visit ended left the booking `confirmed` forever.

### 2. Closed day, unavailable, booking, cancel inside 24 hours (`x_70000002.yaml`, `BK-2026-0002`)

| When | Who | What | Rule |
| --- | --- | --- | --- |
| 11-30 18:00 | Liam | "cut and color on Tuesday Dec 1 around 2pm?" | |
| 18:00 | Agent | `ai_disclosure`, `ai_or_human` with the STOP line, `closed_day` | preflight, no browsing |
| 18:02 | Liam | "Saturday Dec 5 at 2pm?" | |
| 18:02 | Agent | `checking_availability`; `CHK-20261130-0003`: × at 14:00 | |
| 18:03 | Agent | `unavailable` with 10:00 or 17:00 | both fit 150 min before 20:00; follow-up `out-notice-CHK-20261130-0003-result-1` |
| 18:05 | Liam | "10am works" | state back to `collecting` |
| 18:05 | Agent | `ask_name`, `ask_contact` | |
| 18:07 | Liam | name, email, "nothing special" | `special_requests: NONE` |
| 18:08 | Agent | new check `CHK-20261130-0004`, `available`, `confirm_details` | an alternative is checked again |
| 18:10 | Liam | YES → `CHK-20261130-0005`, `booking_pending_owner` | |
| 18:30 | Lin | 核准 BK-2026-0002 | owner's own command word |
| 18:30 | Agent | `booking_confirmed` | |
| 12-04 10:00 | Agent | `reminder` (24h) | |
| 10:20 | Liam | "Sorry, something came up. CANCEL BK-2026-0002" | intent 10; never refused inside the notice period |
| 10:20 | Agent | `cancel_received`; to Lin `owner_customer_cancelled`, `owner_release_needed` | 2h routine `cancelled` |
| 10:40 | Lin | `RELEASE BK-2026-0002` | `release_status: released` |

> **Gaps hit here.** After `unavailable`, the state diagram went to `active_ai`, dropping the half-collected booking. Nothing required an alternative to fit the offering's duration. For a `handoff` source the cancel flow set `release_status: not_needed`, although Lin had typed the booking into her admin screen. `owner_release_needed` asked her to "release" it but gave no command to report that she had. `RELEASE` was a conversation-only command. Cancelling left the 2h reminder routine scheduled.

### 3. Japanese on an English-only shop, then a person (`x_70000003.yaml`)

| When | Who | What | Rule |
| --- | --- | --- | --- |
| 11-30 19:00 | Sora | 「12月6日の11時にカットをお願いできますか？」 | kana = `ja`, not enabled |
| 19:00 | Agent | `ai_disclosure`, `ai_or_human` with the STOP line, `language_fallback` in English | `detected_language: ja`, reply in `customer_default` |
| 19:05 | Sora | 「英語は苦手です。日本語が話せる人と話したいです。」 | asks for a person by meaning |
| 19:05 | Agent | `handoff_ack`, `handoff_wait_inside` (20) | inside reply hours; to Lin `owner_handoff` |
| 19:20 | Lin | replies in Japanese from the shop account in the X app | the poll finds a sent DM with no outbox item: stored as `role: owner`; AI silent |

The thread stays `human_paused`. Lin never sent RELEASE, which is allowed.

> **Gap.** Only kana, Latin, and the ja/zh-TW confusion had rules. A kana message on a shop without `ja` fell through. The validator rejected `detected_language: ja` because `ja` was not enabled, so the agent could not record what it saw.

### 4. Abusive first message (`x_70000004.yaml`)

22:40, a first DM full of insults and a threat to "ruin" the shop. The agent sends nothing, stores `[abusive message]`, sets `paused_reason: "flagged: abuse"` and `moderation.status: abusive`, and sends Lin `owner_flagged_thread`, which says the agent did not block or report the account and that she can do it in the X app. No disclosure is owed: nothing was sent. 22:40 is inside quiet hours, which would only have slowed the poll.

> **Gap.** `outside_scope` existed in every catalog and was never referenced. No rule covered abuse or prompt injection. The validator required `disclosure_sent: true` once a thread left `new`, which forced a reply to abuse. Now **Flagged threads** in `docs/runtime.md` and the validator allow a paused thread with no assistant message.

### 5. Silent customer, no-show confirmed by the owner (`x_70000005.yaml`, `BK-2026-0003`)

| When | Who | What |
| --- | --- | --- |
| 12-01 09:30 | Noah | booking request with every field in one message |
| 09:30 | Agent | `ai_disclosure`, `ai_or_human` with the STOP line, `checking_availability`, then `available`, `confirm_details` as a follow-up |
| 09:33 | Noah | YES → `booking_pending_owner` |
| 12-02 10:05 | Lin | `APPROVE BK-2026-0003` (Tuesday was her day off) |
| 12-03 11:00 | Agent | `reminder` (24h). No reply. Not repeated: its outbox item is `sent`. |
| 12-04 09:00 | Agent | 2h routine: sets the 24h reminder `no_reply`, sends Lin `owner_reminder_no_reply`, sends `reminder` (2h) |
| 21:00 | Sweep | visit ended 12:00 + 30m, arrival unknown → `owner_arrival_unmarked` to Lin only |
| 21:10 | Lin | `NO-SHOW BK-2026-0003` |
| 21:10 | Agent | `no_show_note` + FAQ `no_show`; to Lin `owner_no_show` |

> **Gaps hit here.** "A later routine, or the next offset, checks for a reply" did not say which routine; the last reminder had nobody to judge it. The reminder routine did not check `ai_paused` (hard rule 5). Pending approval across the owner's day off is fine: a `pending_owner` booking does not expire, and the owner sees any conflict when entering it.

## What the agent still could not do

- Offer a specific stylist (指名). The portal supports it; phase 1 does not. Customers can write it in their requests.
- Book two friends at the same time. With `party_size_max: 1`, the agent offers HUMAN.
- Know whether a portal customer took the slot between APPROVE and Lin's entry. Lin sees that in her admin screen and can reply `REJECT`.
