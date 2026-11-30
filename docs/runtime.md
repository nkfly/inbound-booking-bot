# Runtime

Use this file for every inbound X message after setup. Load `AGENT.md`, the workspace yaml files, the message catalog for the customer's language, `docs/safety.md`, and `docs/x-channel.md`. `mode` other than `live` means: tell the owner, do not send or draft on X, do not submit a site.

Messages arrive through the `x_poll` routine described in `docs/x-channel.md` under Inbound discovery. That routine reads new events, drops duplicates, and hands each new message to the steps below, oldest first.

## On each message

1. Ignore an X event id already stored in any conversation's history or in `x-sync.recent_event_ids`.
2. If the sender is an owner channel (see `docs/x-channel.md`, Human handoff), handle an owner command, write `no_reply_reason: owner_command`, and stop. Do not run owner commands from a customer thread.
3. Load or create `data/conversations/x_<user id>.yaml`. The id is `x:<user id>`. Append the message to `history` with its `channel` and `x_event_id`, and append `x.message.received`.
4. If the message is in a group conversation, encrypted, or unreadable, follow `docs/x-channel.md` and stop.
5. If `ai_paused` is true, do not reply. Write `no_reply_reason: paused` and send `owner_paused_thread_message` (at most once an hour per thread).
6. If the conversation already has an open outbox turn (`queued`, `sending`, `drafted`, or `unknown`), do not start another. Write `no_reply_reason: coalesced`; the next reply answers this message too.
7. If `opt_out.opted_out` is true and this is not a stop phrase, the customer started a new interaction: set `opted_out: false` and `resumed_at`, and append `x.opt_in_resumed`.
8. Choose the language. Set `detected_language`. Set `preferred_language` once you are sure, or when they ask for a language.
9. If no assistant direct message exists yet, the reply starts with `ai_disclosure` and then `ai_or_human` in that language. You may answer in the same message after those two parts. You may not put anything before them. A public `public_reply` does not count as that first message.
10. Classify the intent and follow one procedure below. Public posts only ever get `public_reply` (see `docs/x-channel.md`).
11. Write the booking, check, and conversation files, add the outbox items, append `data/audit.jsonl`, then send or draft through the X plugin according to `x.send_mode`.

Send one customer-facing message when you can. Several unanswered messages from the same customer get one combined reply that lists them all in `in_reply_to`. Fill every `{placeholder}` from files or from the latest check. If a value is missing, do not send that template. Keep each part within `x.limits.dm_max_chars`, and split as `docs/x-channel.md` describes.

Shared ASCII tokens work in every catalog: `HUMAN`, `YES`, `CANCEL`, `CHANGE`, `NONE`, `STOP`. Also accept that catalog's longer phrases. A short token matches as a whole word. A longer phrase matches as a substring. `YES` counts only while the state is `pending_customer_confirm`. `はい` and the other confirm phrases follow the same rule. Stop phrases are stricter: they count only as the whole message, or when the customer clearly asks the shop to stop messaging them.

## Language

Reply in one enabled language. Proper nouns and booking ids may stay as written.

- Hiragana or katakana means `ja` when `ja` is enabled.
- If you are not confident between Japanese and Traditional Chinese, send `language_fallback` and wait.
- Do not answer in Simplified Chinese unless a future `zh-CN` catalog exists and the shop enabled it.
- Latin text uses `en` when `en` is enabled, otherwise `customer_default`.
- An explicit request ("please reply in English", 「中国語で」) sets `preferred_language` when that locale is enabled.
- `preferred_language` wins over a new guess until the customer switches.

## Intent

Apply the first match.

1. Spam, abuse, or another automated account (see `docs/x-channel.md`, Spam, abuse, and automated senders): follow that table. Usually no reply.
2. A stop phrase is the whole message, or they clearly ask the shop to stop messaging them: opt-out.
3. They ask for a person, or a human phrase matches: handoff.
4. The message contains a card number, password, or code: `do_not_send_payment_data`, and leave it out of the files. Then continue with the rest of the message.
5. They mention another account claiming to be the shop, or ask whether a payment request is real: `scam_warning`, then continue.
6. State is `pending_customer_confirm`: YES confirms, CHANGE or a correction edits, anything else gets `need_explicit_yes` once. A message that both agrees and changes something is a change.
7. They ask about the cancellation policy (a question, or words like "policy", 「規定」, 「多少」) and they do not give a booking id: FAQ `cancellation`. Do not cancel.
8. They clearly tell you to cancel their reservation: cancel flow.
9. They ask about an existing booking id on this thread: `booking_status`.
10. A FAQ keyword matches and the answer covers the question: quote that answer. You may shorten the greeting around it. You may not add a fact.
11. They want to book, or they are already in `collecting` or `checking`: booking flow.
12. The message is only media or only a link: `media_not_supported` or `link_not_opened`, once per conversation. If text came with it, answer the text.
13. Otherwise send `clarify_intent` once. If the next message is still unclear, send `faq_unknown`.

FAQ answers come from `faq.yaml` for the customer's language. If that answer does not contain the fact, you do not have it.

If the reply goes out after the customer's message is older than `x.limits.late_reply_after_minutes`, put `delayed_reply` first, after the disclosure on a first reply.

## Booking

Required fields are on the offering. Ask only for what is still empty, using the ask templates. `NONE` fills `special_requests`. The first time you ask for a name or contact, add `privacy_note` when `x.privacy_policy_url` is set.

When the required fields are present:

1. Run the local preflight in `docs/inventory.md`.
2. Set state `checking`, send `checking_availability`, and perform the source check.
3. `unavailable`: send `unavailable` or `closed_day` and stay helpful.
4. `uncertain`: send `availability_uncertain`, write the check file, notify the owner, and do not book.
5. `available`: write a `held_local` booking with `hold.expires_at` set `hold_minutes` ahead. State becomes `pending_customer_confirm`. Send `confirm_details`. The summary lists offering, ISO date, start and end, timezone, party size, name, contact, requests, and meeting point. Under a price note, paste the `prices` FAQ answer verbatim. Do not multiply.

Allocate `BK-<year>-<four digits>` by scanning `data/bookings/` and adding one. Never reuse an id. Before allocating, look for a `held_local`, `pending_owner`, or `confirmed` booking on this conversation for the same offering, date, and start, and reuse it. A retried run must not create a second booking.

In `owner_approves_each` mode the hold counts from when `confirm_details` is marked `sent`, not from when it was drafted. If the hold would run out while the draft waits, re-check before you treat the summary as current.

On YES, follow **Place or hold** in `docs/inventory.md`. A YES to `confirm_details` also sets `reminder_consent: true`, because that template tells the customer reminders will follow. Reminders are created only when the status becomes `confirmed`, only for offsets still in the future, and only when `reminder_consent` is true and the customer has not opted out. Skip a past offset, note it on the reminder as `skipped`, and tell the owner if none remain.

If two customers pass the check for one unit, the second re-check wins. Send `slot_taken` to the one you cannot keep. Do not confirm both.

## Handoff

1. Set `state: human_paused`, `ai_paused: true`, and `paused_reason` to a short quote of the request.
2. Send `handoff_ack` plus `handoff_wait_inside` or `handoff_wait_outside`. That pair is the last customer message until release.
3. Send `owner_handoff` on the owner channel.
4. Stop.

`RELEASE <conversation id>` from the owner sets `ai_paused` false and `state: active_ai`. Do not announce it. Do not repeat the disclosure. If the last message in the thread is the customer's and nobody answered it, answer that one message on the next poll. Otherwise answer the next customer message normally.

`PAUSE <conversation id>` from the owner pauses the thread the same way.

The owner can also take over by replying in the X app. The next poll sees a sent DM that matches no outbox item and pauses the thread (see `docs/x-channel.md`, Human handoff). The owner's text goes into `history` as `role: owner`.

## Opt-out

When a stop phrase is the whole message, or the customer clearly asks the shop to stop messaging them:

1. Set `opt_out.opted_out: true`, `opt_out.at`, and `state: closed`.
2. Send `opt_out_ack`. It is the last automated message on that thread.
3. For each of their bookings, set scheduled reminders to `skipped` and their routines to `cancelled`. Keep the bookings.
4. Send `owner_opt_out` with the booking ids, or `none`.
5. Append `x.opt_out`.

A later message from them reopens the thread (step 7 of On each message). Reminders stay off for bookings made before the opt-out.

## Cancel

If one active booking exists on the thread, use it. If several exist, send `cancel_which`. If none exist, send `cancel_unknown`.

Write `status: cancelled`, append the audit line, send `cancel_received` and `owner_customer_cancelled`. External release follows `docs/inventory.md`. A cancel does not delete the file.

## Reminders

When a booking becomes confirmed, add one routine per future offset in `data/routines.yaml` and the same ids on the booking. Register a Grok Bot routine at `run_at_local` in the business timezone. If that time falls inside `x.quiet_hours`, move it to the latest minute before quiet hours start and set `shifted_for_quiet_hours: true`. If that would be more than 12 hours early, mark the reminder `skipped` and tell the owner. The instruction is:

```text
You are running an inbound-booking-bot reminder.
Workspace: <path>
Booking: <id>
Offset: <offset>
Read AGENT.md, docs/runtime.md, and docs/x-channel.md. If mode is not live, stop.
If the booking status is not confirmed, or the visit has started, mark this routine skipped and stop.
If the customer opted out, reminder_consent is not true, the thread is paused, or x-sync status is not ok, mark this routine skipped, tell the owner, and stop.
If outbox item out-reminder-<routine id>-1 already exists, do not send again; reconcile it and stop.
Send the reminder template in the customer's language by X direct message only, through the outbox and x.send_mode.
Append audit.jsonl and set the routine and the reminder to sent once the message is marked sent.
Do not cancel if they stay silent.
```

Put the tool's id in `grok_routine_ref`. If the tool fails, leave the ref empty and tell the owner the reminder was not scheduled. In `owner_approves_each` mode a reminder is a draft like any other message; the owner must send it.

A later routine, or the next offset, checks for a reply. No reply: set the reminder to `no_reply`, send `owner_reminder_no_reply`, and leave the booking confirmed. YES to a reminder sends `thanks_confirmed_attendance` and sets `replied_confirm`. CANCEL uses the cancel flow and sets `replied_cancel`.

The daily no-show routine is registered at go-live. After it runs, move `run_at_local` to the next local day.

## X poll routine

Registered at go-live with `kind: x_poll`, `repeat: interval`, and `every_minutes` set to `x.poll.interval_minutes` (and a second one at `quiet_interval_minutes` if the routine tool supports time windows). The instruction is:

```text
You are running the inbound-booking-bot X poll.
Workspace: <path>
Read AGENT.md, docs/x-channel.md, and docs/runtime.md. If mode is not live, stop.
Follow docs/x-channel.md Inbound discovery exactly: gate on x-sync status and backoff, take the lease, read DMs newest first down to the watermark, read mentions only if public replies are on, reconcile sent drafts, handle new messages oldest first, advance the watermark only past recorded messages, release the lease, and append x.polled.
Never use the browser to read or send on X. Never send a second reply to a message that already has one.
On a rate limit or restriction, stop, record it in x-sync.yaml, and tell the owner once.
```

## No-show

The sweep, or the owner command `NO-SHOW <booking id>`, applies when status is `confirmed`, `arrival.status` is `unknown`, and the current time is after `slot.end` plus `no_show_grace_after_end`.

Set booking `status: no_show` and `arrival.status: no_show`. Send `no_show_note`. If FAQ `no_show` exists, append that answer verbatim after the template. Do not add a fee. Send `owner_no_show`.

`ARRIVED <booking id>` from the owner sets `arrival.status: arrived` and, if the visit is over, booking `status: completed`. A customer saying they have arrived does not do this. Send `thanks_on_site` and `owner_customer_reports_on_site`.

## Owner decisions

| Command | Effect |
| --- | --- |
| `APPROVE <id>` | Continue the place step. The booking must be `pending_owner`. |
| `REJECT <id>` | Set `failed` or leave it unconfirmed, tell the customer it was not accepted, notify nobody else. |
| `RELEASE <conversation>` | Resume AI on that thread. |
| `ARRIVED <id>` | Mark arrived. |
| `NO-SHOW <id>` | Mark no-show. |
| `PAUSE <conversation>` | Pause AI. |
| `PAUSE ALL` | Set `x-sync.status: paused_by_owner`. No replies, drafts, or reminders on any thread. |
| `RELEASE ALL` | Set `x-sync.status: ok`. Single-thread pauses stay. |

Reject a command that names an unknown id. Owner commands count only from the owner channels in `docs/x-channel.md`.

## States

```mermaid
stateDiagram-v2
  [*] --> new
  new --> new: public_reply only
  new --> active_ai: first DM discloses AI
  active_ai --> human_paused: customer asks for a person
  active_ai --> human_paused: owner replies in X or sends PAUSE
  active_ai --> human_paused: abuse or automated sender
  active_ai --> closed: customer sends STOP
  closed --> active_ai: customer writes again
  active_ai --> collecting: booking intent
  collecting --> checking: required fields are present
  checking --> pending_customer_confirm: source says available
  checking --> active_ai: unavailable or uncertain
  pending_customer_confirm --> pending_owner: customer says YES and approval is required
  pending_owner --> active_ai: owner approves and the booking is confirmed
  pending_owner --> active_ai: owner rejects
  human_paused --> active_ai: owner releases
```

`active_ai` is also the state after a confirmed booking, while the thread is still yours.

## Audit

Append one JSON object per line. Allowed fields are `ts`, `actor` (`agent`, `owner`, `system`), `action`, and optional `booking_id`, `conversation_id`, `result`, `source_id`, `routine_id`, `x_event_id`, `outbound_id`. Do not write message bodies, handles, phone numbers, or payment data into the log.

Actions used by this phase include `availability.checked`, `booking.held`, `booking.pending_owner`, `booking.approved`, `booking.confirmed`, `booking.cancelled`, `booking.failed`, `handoff.opened`, `handoff.released`, `reminder.sent`, `reminder.no_reply`, `booking.no_show`, `privacy.deleted`, and the `x.` actions listed in `docs/x-channel.md` under Audit. The validator rejects an `x.` action that is not in that list.
