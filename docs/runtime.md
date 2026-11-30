# Runtime

Use this file for every inbound X message after setup. Load `AGENT.md`, the workspace yaml files, the message catalog for the customer's language, and `docs/safety.md`. `mode` other than `live` means: tell the owner, do not send on X, do not submit a site.

## On each message

1. Ignore a message id you already stored in that conversation's history.
2. If the sender is the owner channel, handle an owner command and stop. Do not run owner commands from a customer thread.
3. Load or create `data/conversations/x_<user id>.yaml`. The id is `x:<user id>`.
4. If `ai_paused` is true, do not reply. You may append the inbound text to the history and tell the owner that a paused thread received a message.
5. Choose the language. Set `detected_language`. Set `preferred_language` once you are sure, or when they ask for a language.
6. If this is the first assistant turn, the reply starts with `ai_disclosure` and then `ai_or_human` in that language. You may answer in the same message after those two parts. You may not put anything before them.
7. Classify the intent and follow one procedure below.
8. Write files, append `data/audit.jsonl`, then send.

Send one customer-facing message when you can. Fill every `{placeholder}` from files or from the latest check. If a value is missing, do not send that template.

Shared ASCII tokens work in every catalog: `HUMAN`, `YES`, `CANCEL`, `CHANGE`, `NONE`. Also accept that catalog's longer phrases. A short token matches as a whole word. A longer phrase matches as a substring. `YES` counts only while the state is `pending_customer_confirm`. `はい` and the other confirm phrases follow the same rule.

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

1. They ask for a person, or a human phrase matches: handoff.
2. State is `pending_customer_confirm`: YES confirms, CHANGE or a correction edits, anything else gets `need_explicit_yes` once. A message that both agrees and changes something is a change.
3. They ask about the cancellation policy (a question, or words like "policy", 「規定」, 「多少」) and they do not give a booking id: FAQ `cancellation`. Do not cancel.
4. They clearly tell you to cancel their reservation: cancel flow.
5. They ask about an existing booking id on this thread: `booking_status`.
6. A FAQ keyword matches and the answer covers the question: quote that answer. You may shorten the greeting around it. You may not add a fact.
7. They want to book, or they are already in `collecting` or `checking`: booking flow.
8. Otherwise send `clarify_intent` once. If the next message is still unclear, send `faq_unknown`.

FAQ answers come from `faq.yaml` for the customer's language. If that answer does not contain the fact, you do not have it.

## Booking

Required fields are on the offering. Ask only for what is still empty, using the ask templates. `NONE` fills `special_requests`.

When the required fields are present:

1. Run the local preflight in `docs/inventory.md`.
2. Set state `checking`, send `checking_availability`, and perform the source check.
3. `unavailable`: send `unavailable` or `closed_day` and stay helpful.
4. `uncertain`: send `availability_uncertain`, write the check file, notify the owner, and do not book.
5. `available`: write a `held_local` booking with `hold.expires_at` set `hold_minutes` ahead. State becomes `pending_customer_confirm`. Send `confirm_details`. The summary lists offering, ISO date, start and end, timezone, party size, name, contact, requests, and meeting point. Under a price note, paste the `prices` FAQ answer verbatim. Do not multiply.

Allocate `BK-<year>-<four digits>` by scanning `data/bookings/` and adding one. Never reuse an id.

On YES, follow **Place or hold** in `docs/inventory.md`. Reminders are created only when the status becomes `confirmed`, and only for offsets still in the future. Skip a past offset, note it on the reminder as `skipped`, and tell the owner if none remain.

If two customers pass the check for one unit, the second re-check wins. Send `slot_taken` to the one you cannot keep. Do not confirm both.

## Handoff

1. Set `state: human_paused`, `ai_paused: true`, and `paused_reason` to a short quote of the request.
2. Send `handoff_ack` plus `handoff_wait_inside` or `handoff_wait_outside`. That pair is the last customer message until release.
3. Send `owner_handoff` on the owner channel.
4. Stop.

`RELEASE <conversation id>` from the owner sets `ai_paused` false and `state: active_ai`. Do not announce it. Answer the next customer message normally. Do not repeat the disclosure.

`PAUSE <conversation id>` from the owner pauses the thread the same way.

## Cancel

If one active booking exists on the thread, use it. If several exist, send `cancel_which`. If none exist, send `cancel_unknown`.

Write `status: cancelled`, append the audit line, send `cancel_received` and `owner_customer_cancelled`. External release follows `docs/inventory.md`. A cancel does not delete the file.

## Reminders

When a booking becomes confirmed, add one routine per future offset in `data/routines.yaml` and the same ids on the booking. Register a Grok Bot routine at `run_at_local` in the business timezone. The instruction is:

```text
You are running an inbound-booking-bot reminder.
Workspace: <path>
Booking: <id>
Offset: <offset>
Read AGENT.md and docs/runtime.md. If mode is not live, stop.
If the booking status is not confirmed, mark this routine skipped and stop.
Send the reminder template in the customer's language by X direct message only.
Append audit.jsonl and set the routine and the reminder to sent.
Do not cancel if they stay silent.
```

Put the tool's id in `grok_routine_ref`. If the tool fails, leave the ref empty and tell the owner the reminder was not scheduled.

A later routine, or the next offset, checks for a reply. No reply: set the reminder to `no_reply`, send `owner_reminder_no_reply`, and leave the booking confirmed. YES to a reminder sends `thanks_confirmed_attendance` and sets `replied_confirm`. CANCEL uses the cancel flow and sets `replied_cancel`.

The daily no-show routine is registered at go-live. After it runs, move `run_at_local` to the next local day.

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

Reject a command that names an unknown id.

## States

```mermaid
stateDiagram-v2
  [*] --> new
  new --> active_ai: first reply discloses AI
  active_ai --> human_paused: customer asks for a person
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

Append one JSON object per line. Allowed fields are `ts`, `actor` (`agent`, `owner`, `system`), `action`, and optional `booking_id`, `conversation_id`, `result`, `source_id`, `routine_id`. Do not write message bodies, phone numbers, or payment data into the log.

Actions used by this phase include `availability.checked`, `booking.held`, `booking.pending_owner`, `booking.approved`, `booking.confirmed`, `booking.cancelled`, `booking.failed`, `handoff.opened`, `handoff.released`, `reminder.sent`, `reminder.no_reply`, `booking.no_show`, and `x.rate_limited`.
