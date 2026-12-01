# Data model

The owner's workspace holds configuration and records. This repository holds schemas and a fictional example. Do not commit a real workspace.

```text
workspace/
  business.yaml
  inventory.yaml
  faq.yaml
  handoff.yaml
  messages/                 optional full-file overrides of templates/messages
  data/
    bookings/BK-YYYY-NNNN.yaml
    conversations/tg_<chat id>.yaml
    checks/CHK-YYYYMMDD-NNNN.yaml
    routines.yaml
    setup-status.yaml
    telegram-sync.yaml
    audit.jsonl
```

`schema_version` is `1` on every file. Schemas are in `config/schemas/`. `python3 tools/validate.py <workspace>` checks the shape, the cross-references, and the hard safety flags.

## business.yaml

Who the shop is, which languages are on, the timezone, the Telegram bot settings, approval flags, reminder offsets, and `mode`. `fixture` is `template`, `example`, or `owner`. Only `owner` may become `live`, and only after `YES I UNDERSTAND`, a verified bot (`telegram.connected`), a linked owner account, and `YES GO LIVE`.

In the `business` block only `id` and `description` (what the shop offers) are required. `display_name`, `legal_name`, `kind`, `operator`, and `location` (with `postal_code`, `address`, `public_area`, and `meeting_point`) are optional. Write them only when the owner gives them; when present they must still be valid, and a `location` block needs `country: JP`.

`telegram` holds the channel settings: `bot_username` and `bot_id` from `getMe`, `token_env` (always `TELEGRAM_BOT_TOKEN`; the token itself is never in a file), `connected`, `verified_at`, `owner_user_id` and `owner_link`, `send_mode`, `chat_types` (only `private`), `profile`, `privacy_policy_url`, `allowed_link_domains`, `poll`, `quiet_hours`, and `limits`. Their meaning and defaults are in `docs/telegram-channel.md`. A live workspace needs a verified bot and a linked owner.

`data_dir` is a relative path inside the workspace. `notes_for_agent` is for the agent, not a customer-facing fact.

## inventory.yaml

Offerings and sources. See `docs/inventory.md`. Hours here are when a visit may happen. An offering may add `units_per_guest` (each guest takes their own unit) and `resource_options` (named stylists or rooms a customer can ask for, with a `name` in every customer language and the owner language).

## faq.yaml

The only prose you may quote as shop fact. `unknown_policy` is `escalate`. Required ids: `access`, `prices`, `payment`, `cancellation`, `languages`, `hours`.

## handoff.yaml

Where the owner is reached and when they answer. Hours here are human-reply hours. They may be longer or shorter than visit hours.

## Booking

`data/bookings/BK-2026-0001.yaml` is the record of one reservation. Status moves in one direction except that a confirmed booking can later become `cancelled`, `completed`, or `no_show`. These values are for the files and the audit log. A customer is told the matching status text from the catalog, never the value itself (**Customer-facing text** in `docs/runtime.md`).

| Status | Meaning |
| --- | --- |
| `held_local` | Summary shown. Expires at `hold.expires_at`. Not a promise. |
| `pending_owner` | Customer said YES. Waiting for the owner, or for an external write the owner must approve. |
| `confirmed` | The shop has accepted, and any required external write succeeded. |
| `cancelled` | Customer or shop cancelled. File is kept. |
| `completed` | Owner marked the customer arrived and the visit is over. |
| `no_show` | The owner marked it, or the sweep did with `auto_mark_no_show: true`. |
| `failed` | External write failed, or the owner rejected it. The customer was told it is not confirmed. |
| `expired` | A `held_local` hold passed `hold.expires_at`, or a re-check lost the slot. It no longer blocks the slot. |

`resource_option_ids` lists the named units the customer chose (a 指名 stylist, a room), by their `resource_options` id. It is absent or empty for no preference. The booking uses party size × `units_per_guest` units, or one unit when the offering has no `units_per_guest`.

`external_reservation` says what happened on the outside site. `not_submitted` means you never sent it. `release_status: pending_owner` means the customer cancelled and the site may still list them; `released` means the owner or you removed it.

`owner_approval.required` is true when `require_owner_approval_before_external_booking` is true or the source's `book.method` is `handoff`.

A reminder entry points at a routine in `data/routines.yaml` by `routine_id`. A reminder whose offset had already passed when the booking was confirmed is `skipped` with an empty `routine_id`.

The worked examples are `examples/kyoto-kimono/data/bookings/` and `examples/tokyo-salon/data/bookings/`.

## Conversation

One file per Telegram private chat, named by `telegram_chat_id`, which equals `customer.telegram_user_id`. `customer.username` and `first_name` are what Telegram reports and may be missing; `start_param` is the deep-link parameter, if any. `disclosure_sent` becomes true when the first assistant message is stored, and that message must start with the disclosure template. A flagged thread can be paused before any assistant message; it stays `disclosure_sent: false`. Each customer message keeps its `update_id` and `telegram_message_id`; an update id that is already stored is never handled again. `last_inbound_message_id` is the newest customer message.

`detected_language` is what the customer wrote, as a locale code, even when that language is not enabled (`ko`). `preferred_language` is an enabled customer language or empty. The first assistant message is in `preferred_language`, else `detected_language` if enabled, else `customer_default`.

`collected` is the scratch copy of the booking fields, including `resource_option_ids` once the customer names a unit. The booking file is the record after a hold exists. `active_booking_id` is the latest booking on the thread, whatever its status.

Each history item may carry `channel` (`telegram`), `update_id` and `command` (customer messages), `telegram_message_id`, `outbound_id` (assistant messages and the owner's `SAY` messages), `edited_by_owner`, and `no_reply_reason` (customer messages the bot deliberately did not answer).

`outbox` is the send queue and the idempotency record. One item per message part:

| Field | Meaning |
| --- | --- |
| `id` | `out-<customer message id>-<part>`, `out-reminder-<routine id>-1`, `out-notice-<booking or check id>-<event>-1`, or `out-say-<n>-1`. Never reused. |
| `turn` | Groups the parts of one reply. Only one turn may be open at a time. |
| `in_reply_to` | Customer message ids this turn answers. A customer message is answered by at most one sent turn. |
| `kind` | `reply`, `reminder`, `notice`, or `owner_message` (a `SAY`). |
| `status` | `queued`, `sending`, `drafted`, `sent`, `discarded`, `expired`, `failed`, `unknown`, or `superseded`. Open means `queued`, `sending`, `drafted`, or `unknown`. |
| `telegram_message_id`, `sent_at` | Set from the `sendMessage` result once sent. |
| `error` | The Telegram error code and a short slug, such as `403.blocked` or `400.too_long`. Never the message body. |

A `sent` item appears exactly once in `history` with the same `outbound_id`, holding the text the customer received.

`opt_out`, `reminder_consent`, `moderation`, and `delivery` record the customer's STOP, their agreement to reminders, spam or abuse handling, and whether the bot can still deliver to the chat (`ok`, `blocked`, `undeliverable`). See `docs/telegram-channel.md`.

## Telegram sync

`data/telegram-sync.yaml` is the poll routine's state: channel `status`, `backoff_until` and `backoff_step`, `last_update_id` (the next `getUpdates` uses `offset` = `last_update_id` + 1), `webhook_cleared_at`, the run `lock`, the send counters in `sends`, and `recent_update_ids` (the last 500 handled or ignored update ids, none above `last_update_id`). It is created at go-live. A live workspace without it does not validate. It never holds the token.

## Availability check

One file per check, written before you announce the result. `units_needed` and `resource_option_ids` record what the check had to prove free for a group or a named unit. `CHK-YYYYMMDD-NNNN` uses the date the check ran in `business.timezone` and the next number for that date. `evidence` is a quotation of the page, calendar, or the owner's reply. The example check is marked fictional on purpose.

## Routines

`data/routines.yaml` is the ledger of Grok Bot routines. `kind: reminder` points at one booking and one offset; `shifted_for_quiet_hours: true` means it was moved earlier out of `telegram.quiet_hours`. `kind: no_show_sweep` repeats daily and runs the whole **Daily sweep** in `docs/runtime.md`. `kind: telegram_poll` repeats on an interval of `every_minutes`. `grok_routine_ref` is empty until the routine tool returns an id. An empty ref means it is not actually scheduled.

## Setup status

`data/setup-status.yaml` remembers the gates in `docs/setup.md` so a later session can resume. The blank template ships it with every gate `not_started`, along with an empty `routines.yaml` and `audit.jsonl`.

## Audit

`data/audit.jsonl` is append-only. One JSON object per line. It is an index of actions, not a second copy of the customer's contact details.

## Overrides

To change wording for one shop, copy the whole locale file from `templates/messages/` into `workspace/messages/` and edit it. Keep every key. The validator accepts the override only when it still has the full key set.

## Retention

Keep bookings through the visit and the no-show window. When a customer asks you to delete their details, within 24 hours replace the name, contact, requests, `collected` values, every history `text`, and every outbox `text` in their conversation and bookings with `[deleted]`, and append an audit action `privacy.deleted` with ids only. The files stay valid that way. Say that you will do it, then do it, then confirm. The owner remains the party responsible for the personal data. See `docs/safety.md`.

## Sharing a workspace

Never publish an owner workspace. To share one for a bug report or as a new example, copy it and make the copy fictional: replace every name, username, Telegram id, contact, address, and URL with invented ones (`example.com`, `…_demo_bot`); set `fixture: example`, `mode: dry_run`, `telegram.connected: false`, `telegram.owner_user_id` empty and `owner_link` back to `not_linked`, `go_live` back to empty, and the `telegram_bot` and `go_live` gates to `skipped_dry_run` and `not_started`; mark the safety acknowledgement, bookings, conversations, checks, routine ledger, and `telegram-sync.yaml` as fictional (`fictional_sample: true`, `"sample": true`, and "fictional" in `notes_for_agent`, `safety_ack.note`, and check `evidence`). `examples/tokyo-salon/` was made this way from the walkthrough in `docs/walkthroughs/tokyo-salon.md`.
