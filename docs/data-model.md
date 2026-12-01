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

One file per Telegram private chat, named by `telegram_chat_id`, which equals `customer.telegram_user_id`. `customer.username` and `first_name` are what Telegram reports and may be missing; `start_param` is the deep-link parameter, if any. `disclosure_sent` becomes true when the first assistant message is stored, and that message must start with the disclosure template. A flagged thread can be paused before any assistant message; it stays `disclosure_sent: false`. In live workspaces every customer message keeps both `update_id` and `telegram_message_id`. Update ids are unique across the bot, and message ids are unique within a chat. Dry-run and rehearsal transcripts may omit Telegram ids. `last_inbound_message_id` is the newest customer message.

`detected_language` is what the customer wrote, as a locale code, even when that language is not enabled (`ko`). `preferred_language` is an enabled customer language or empty. The first assistant message is in `preferred_language`, else `detected_language` if enabled, else `customer_default`.

`collected` is the scratch copy of the booking fields, including `resource_option_ids` once the customer names a unit. The booking file is the record after a hold exists. `active_booking_id` is the latest booking on the thread, whatever its status.

Each history item may carry `channel` (`telegram`), `update_id` and `command` (customer messages), `telegram_message_id`, `outbound_id` (assistant messages and the owner's `SAY` messages), `edited_by_owner`, and `no_reply_reason` (customer messages the bot deliberately did not answer).

`outbox` is the send queue and the idempotency record. One item per message part:

| Field | Meaning |
| --- | --- |
| `id` | `out-<customer message id>-<part>`, `out-reminder-<routine id>-1`, `out-notice-<booking or check id>-<event>-1`, or `out-say-<command id>-1`. Keep ids stable across replay. |
| `turn` | Groups the parts of one reply. Only one turn may be open at a time. |
| `in_reply_to` | Customer message ids this turn answers. A customer message is answered by at most one sent turn. |
| `kind` | `reply`, `reminder`, `notice`, `owner_message` for `SAY`, or `opt_out_ack` for the one-time STOP acknowledgement. |
| `status` | `queued`, `sending`, `drafted`, `sent`, `discarded`, `expired`, `failed`, `unknown`, or `superseded`. Open means `queued`, `sending`, `drafted`, or `unknown`. |
| `telegram_message_id`, `sent_at` | Set once sent. A live sent item must have the same Telegram message id as its delivered history entry. |
| `approved_at` | Recorded before customer dispatch for owner-approved drafts and explicit `SAY`. Preserve it on a 429 requeue. |
| `attempted_at` | Written when the send helper claims the item as `sending`. |
| `opt_out_at` | Identifies the STOP episode for an `opt_out_ack`. |
| `owner_alert` | Catalog key for a persisted delivery alert. Clear it after telling the owner in Grok chat. |
| `error` | The Telegram error code and a short slug, such as `403.blocked` or `400.too_long`. Never the message body. |

A `sent` item appears exactly once in `history` with the same `outbound_id`, holding the text the customer received.

`opt_out`, `reminder_consent`, `moderation`, and `delivery` record the customer's STOP, their agreement to reminders, spam or abuse handling, and whether the bot can still deliver to the chat (`ok`, `blocked`, `undeliverable`). See `docs/telegram-channel.md`.

## Telegram sync

`data/telegram-sync.yaml` stores the cursor, the activation time and last drained id, transport health, the independent `owner_paused` flag, backoff, the lease, and send-attempt counters. `recent_update_ids` mirrors the last 500 handled markers. `last_update_id` follows journal order and may enter a new sequence after a long idle period. `poll_caught_up` is set by a short page in the current lease. Go-live creates the sync file.

`data/telegram-journal.json` keeps two lists. `pending` holds normalized, private inbound messages with their update and message ids, chat id, timestamp and applicable text. Ignored updates hold just their id, kind and reason. `handled` holds only the id, kind and, for owner entries, a normalized command verb or `IGNORED`. The commit removes pending text, including owner command arguments. Keep handled markers for dedupe and never copy their companion runtime files to a public repo.

For an older live workspace, stop its routines and return it to dry run before upgrading. Reconcile old cursor, history and outbox entries against the available evidence, including interrupted sends and owner commands, before seeding the new handled markers. Restore missing Telegram ids only when you have the original receipts. Run live readiness validation before re-enabling the routines and delivery.

### Telegram transactions

Every routine and owner command uses `tools/telegram_state.py` and the same lease when changing runtime files. Read files after acquiring the lease. Prepare complete replacement bodies in memory or a private temporary file. Use the same local filesystem for the workspace and run these commands on its host. All cooperating writers must use the helper and leave the lock inode in place.

```bash
python3 tools/telegram_state.py --workspace "$workspace" --lease "$lease" commit < "$transaction_json"
```

The JSON object accepts:

| Key | Value |
| --- | --- |
| `updates` | Pending update ids handled by the commit, as a consecutive prefix in journal order. Omit for a local routine or Grok owner action. |
| `owner_commands` | Map each handled owner update id (as a string) to its normalized command verb or `IGNORED`. |
| `files` | Map paths relative to the data directory to complete text bodies. Allowed paths are conversation, booking and availability-check YAML files, `routines.yaml`, and `audit.jsonl`. Include existing audit lines before new ones. |
| `owner_paused` | Set only when the owner changes the global pause. |

The helper writes a durable transaction plan, installs each file by atomic replacement, and removes the plan only after all writes are durable. The plan commits the local effects, handled markers and cursor as one unit. If a process dies during installation, the next operation replays the same replacements before it reads state. If it dies before the plan commits, the pending update remains available. A pending message, history item or partial plan alone cannot advance the cursor.

Do not dispatch a Telegram message before its local transaction commits. For an external booking submit or cancel that must run while an update is pending, use the `checkpoint` command with a `files` object to persist the pre-attempt record before the external action. On restart reconcile the recorded attempt with the external system before deciding whether any new action is safe. Reconcile holds and reminders from a sent outbox record before starting any further work that depends on them.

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

Never publish an owner workspace. To share one for a bug report or as a new example, copy it and make the copy fictional: replace every name, username, Telegram id, contact, address, and URL with invented ones (`example.com`, `…_demo_bot`); set `fixture: example`, `mode: dry_run`, `telegram.connected: false`, `telegram.owner_user_id` empty and `owner_link` back to `not_linked`, `go_live` back to empty, and the `telegram_bot` and `go_live` gates to `skipped_dry_run` and `not_started`; mark the safety acknowledgement, bookings, conversations, checks, routine ledger, `telegram-sync.yaml`, and `telegram-journal.json` as fictional (`fictional_sample: true`, `"sample": true`, and "fictional" in `notes_for_agent`, `safety_ack.note`, and check `evidence`). `examples/tokyo-salon/` was made this way from the walkthrough in `docs/walkthroughs/tokyo-salon.md`.
